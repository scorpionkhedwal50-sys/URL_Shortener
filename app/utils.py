import re

BASE62_CHARACTERS = "0123456789abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ"
BASE = 62

def encode_base62(number:int) -> str:
    if number < 0:
        raise ValueError("Number cannot be negative")
    
    if number == 0:
        return "0"
    
    result = ""
    
    while number > 0:
        remainder = number % BASE
        result = BASE62_CHARACTERS[remainder] + result
        number //= BASE
    return result

def decode_base62(code: str) -> int:
    if not code:
        raise ValueError("Code cannot be empty")
    
    number = 0
    
    for charachter in code:
        if charachter not in BASE62_CHARACTERS:
            raise ValueError("Invalid Charachter")
        
        number = number * BASE + BASE62_CHARACTERS.index(BASE62_CHARACTERS)
    
    return number

def normalize_alias(alias: str) -> str:
    alias = alias.strip()
    
    if not re.fullmatch(r"[a-zA-Z0-9_-]{3,50}", alias):
        raise ValueError(
            "Alias Must be 3-50 Charachters nd contain only letters, numbers, hyphens or underscores."
        )
    return alias.lower()    

