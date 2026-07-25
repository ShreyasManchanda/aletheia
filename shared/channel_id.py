def channel_name_to_id(channel_name: str) -> str:
    if channel_name.startswith("#"):
        return "C" + channel_name[1:].replace("-", "").replace("_", "")
    return channel_name
