def normalize_entity(name: str) -> str:
    return name.lower().replace("-", "").replace("_", "").replace(" ", "")
