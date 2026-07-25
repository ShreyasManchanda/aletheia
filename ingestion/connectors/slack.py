import json
import os
from datetime import datetime
from glob import glob
from typing import AsyncIterator

from shared.patterns import JIRA_TICKET_PATTERN, GITHUB_CLOSING_PATTERN, GITHUB_REF_PATTERN
from shared.types import RawDocument, NormalizedChunk
from shared.channel_id import channel_name_to_id
from ingestion.connectors.base import BaseConnector
from ingestion.normalizer import normalize


DEMO_MODE = os.environ.get("DEMO_MODE", "false").lower() == "true"
MOCK_SLACK_DIR = os.environ.get("MOCK_SLACK_DIR", "data/mock/slack")


class SlackConnector(BaseConnector):
    def __init__(self, max_sessions: int = 100):
        self.max_sessions = max_sessions
        self.demo_mode = DEMO_MODE
    
    async def bulk_pull(self, since: datetime | None = None) -> AsyncIterator[RawDocument]:
        if self.demo_mode:
            async for raw_doc in self._pull_from_mock_files():
                yield raw_doc
        else:
            pass
    
    async def _pull_from_mock_files(self) -> AsyncIterator[RawDocument]:
        pattern = os.path.join(MOCK_SLACK_DIR, "sessions_*.json")
        files = sorted(glob(pattern))
        
        session_count = 0
        
        for filepath in files:
            if session_count >= self.max_sessions:
                break
            
            with open(filepath, "r", encoding="utf-8") as f:
                messages = json.load(f)
            
            thread_ts_set = self._collect_thread_ts_values(messages)
            
            sessions = self._group_into_sessions(messages)
            
            for session in sessions:
                if session_count >= self.max_sessions:
                    break
                
                raw_doc = self._parse_session(session, thread_ts_set)
                if raw_doc:
                    yield raw_doc
                    session_count += 1
            
            threads = self._extract_threads(messages)
            for thread in threads:
                if session_count >= self.max_sessions:
                    break
                
                raw_doc = self._parse_thread(thread)
                if raw_doc:
                    yield raw_doc
                    session_count += 1
            
            bot_messages = self._extract_bot_messages(messages)
            for bot_msg in bot_messages:
                if session_count >= self.max_sessions:
                    break
                
                raw_doc = self._parse_bot_message(bot_msg)
                if raw_doc:
                    yield raw_doc
                    session_count += 1
    
    def _collect_thread_ts_values(self, messages: list[dict]) -> set[str]:
        thread_ts_set: set[str] = set()
        for m in messages:
            thread_ts = m.get("ThreadTs", "")
            if thread_ts:
                thread_ts_set.add(thread_ts)
        return thread_ts_set
    
    def _group_into_sessions(self, messages: list[dict]) -> list[list[dict]]:
        session_messages = [
            m for m in messages
            if not m.get("ThreadTs") and not m.get("BotName")
        ]
        
        if not session_messages:
            return []
        
        session_messages.sort(key=lambda m: m.get("Time", ""))
        
        sessions = []
        current_session = [session_messages[0]]
        
        for i in range(1, len(session_messages)):
            prev = session_messages[i - 1]
            curr = session_messages[i]
            
            prev_time = datetime.fromisoformat(prev.get("Time", "").replace("Z", "+00:00")) if prev.get("Time") else None
            curr_time = datetime.fromisoformat(curr.get("Time", "").replace("Z", "+00:00")) if curr.get("Time") else None
            
            prev_channel = prev.get("Channel", "")
            curr_channel = curr.get("Channel", "")
            
            if prev_channel == curr_channel and prev_time and curr_time:
                gap_minutes = (curr_time - prev_time).total_seconds() / 60
                
                if gap_minutes <= 30:
                    current_session.append(curr)
                else:
                    sessions.append(current_session)
                    current_session = [curr]
            else:
                if current_session:
                    sessions.append(current_session)
                current_session = [curr]
        
        if current_session:
            sessions.append(current_session)
        
        return sessions
    
    def _extract_threads(self, messages: list[dict]) -> list[list[dict]]:
        threads_by_ts: dict[str, list[dict]] = {}
        
        for m in messages:
            thread_ts = m.get("ThreadTs", "")
            if thread_ts and not m.get("BotName"):
                if thread_ts not in threads_by_ts:
                    threads_by_ts[thread_ts] = []
                threads_by_ts[thread_ts].append(m)
        
        return list(threads_by_ts.values())
    
    def _extract_bot_messages(self, messages: list[dict]) -> list[dict]:
        return [m for m in messages if m.get("BotName")]
    
    def _parse_session(self, session: list[dict], thread_ts_set: set[str] | None = None) -> RawDocument | None:
        if not session:
            return None
        
        channel = session[0].get("Channel", "")
        channel_id = channel_name_to_id(channel)
        
        first_time = datetime.fromisoformat(session[0].get("Time", "").replace("Z", "+00:00")) if session[0].get("Time") else datetime.utcnow()
        last_time = datetime.fromisoformat(session[-1].get("Time", "").replace("Z", "+00:00")) if session[-1].get("Time") else datetime.utcnow()
        
        session_start_ts = session[0].get("MsgID", "").split(".")[0]
        source_doc_id = f"{channel_id}_{session_start_ts}"
        
        thread_parent_ts: list[str] = []
        if thread_ts_set:
            for msg in session:
                msg_id = msg.get("MsgID", "")
                if msg_id in thread_ts_set:
                    thread_parent_ts.append(msg_id)
        
        text_parts = []
        for msg in session:
            time_str = msg.get("Time", "")[11:16] if msg.get("Time") else ""
            user = msg.get("UserName", "unknown")
            body = msg.get("Text", "")
            text_parts.append(f"[{time_str} {user}] {body}")
        
        text = "\n".join(text_parts)
        
        first_author = session[0].get("UserName", "unknown")
        author_email = f"{first_author}@slack.com"
        
        mentioned_tickets = [m.group(1) for m in JIRA_TICKET_PATTERN.finditer(text)]
        mentioned_issues = [m.group(1) for m in GITHUB_CLOSING_PATTERN.finditer(text)]
        mentioned_issues.extend([m.group(1) for m in GITHUB_REF_PATTERN.finditer(text)])
        
        return RawDocument(
            source="slack",
            source_native_id=source_doc_id,
            text=text,
            author_email=author_email.lower(),
            created_at=first_time,
            metadata={
                "project_key": "",
                "source_scope": channel_id,
                "source_scope_name": channel,
                "mentioned_ticket_ids": mentioned_tickets,
                "mentioned_issue_refs": mentioned_issues,
                "doc_type": "session",
                "channel": channel,
                "message_count": len(session),
                "session_window_minutes": int((last_time - first_time).total_seconds() / 60),
                "thread_parent_ts": thread_parent_ts,
            }
        )
    
    def _parse_thread(self, thread: list[dict]) -> RawDocument | None:
        if not thread:
            return None
        
        thread.sort(key=lambda m: m.get("Time", ""))
        
        channel = thread[0].get("Channel", "")
        channel_id = channel_name_to_id(channel)
        thread_ts = thread[0].get("ThreadTs", "")
        
        source_doc_id = thread_ts if thread_ts else f"{channel_id}_thread_{thread[0].get('MsgID', 'unknown')}"
        
        text_parts = []
        for msg in thread:
            time_str = msg.get("Time", "")[11:16] if msg.get("Time") else ""
            user = msg.get("UserName", "unknown")
            body = msg.get("Text", "")
            text_parts.append(f"[{time_str} {user}] {body}")
        
        text = "\n".join(text_parts)
        
        first_author = thread[0].get("UserName", "unknown")
        author_email = f"{first_author}@slack.com"
        
        first_time = datetime.fromisoformat(thread[0].get("Time", "").replace("Z", "+00:00")) if thread[0].get("Time") else datetime.utcnow()
        
        mentioned_tickets = [m.group(1) for m in JIRA_TICKET_PATTERN.finditer(text)]
        mentioned_issues = [m.group(1) for m in GITHUB_CLOSING_PATTERN.finditer(text)]
        mentioned_issues.extend([m.group(1) for m in GITHUB_REF_PATTERN.finditer(text)])
        
        return RawDocument(
            source="slack",
            source_native_id=source_doc_id,
            text=text,
            author_email=author_email.lower(),
            created_at=first_time,
            metadata={
                "project_key": "",
                "source_scope": channel_id,
                "source_scope_name": channel,
                "mentioned_ticket_ids": mentioned_tickets,
                "mentioned_issue_refs": mentioned_issues,
                "doc_type": "thread",
                "channel": channel,
                "thread_ts": thread_ts,
                "reply_count": len(thread),
            }
        )
    
    def _parse_bot_message(self, bot_msg: dict) -> RawDocument | None:
        if not bot_msg:
            return None
        
        channel = bot_msg.get("Channel", "")
        channel_id = channel_name_to_id(channel)
        msg_id = bot_msg.get("MsgID", "")
        
        source_doc_id = f"{channel_id}_bot_{msg_id}"
        
        text = bot_msg.get("Text", "")
        bot_name = bot_msg.get("BotName", "unknown")
        
        created_at = datetime.fromisoformat(bot_msg.get("Time", "").replace("Z", "+00:00")) if bot_msg.get("Time") else datetime.utcnow()
        
        mentioned_tickets = [m.group(1) for m in JIRA_TICKET_PATTERN.finditer(text)]
        mentioned_issues = [m.group(1) for m in GITHUB_CLOSING_PATTERN.finditer(text)]
        mentioned_issues.extend([m.group(1) for m in GITHUB_REF_PATTERN.finditer(text)])
        
        return RawDocument(
            source="slack",
            source_native_id=source_doc_id,
            text=f"[{bot_name}] {text}",
            author_email=f"{bot_name}@bot.slack.com",
            created_at=created_at,
            metadata={
                "project_key": "",
                "source_scope": channel_id,
                "source_scope_name": channel,
                "mentioned_ticket_ids": mentioned_tickets,
                "mentioned_issue_refs": mentioned_issues,
                "doc_type": "bot",
                "channel": channel,
                "bot_name": bot_name,
                "msg_id": msg_id,
            }
        )
    
    async def normalize(self, raw: RawDocument) -> NormalizedChunk:
        return normalize(raw)
    
    async def ingest(self) -> list[NormalizedChunk]:
        from ingestion.chunker import chunk
        
        chunks = []
        async for raw_doc in self.bulk_pull():
            normalized = await self.normalize(raw_doc)
            chunks.extend(chunk(normalized))
        return chunks
