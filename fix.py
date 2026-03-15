import re

with open("settings_dialog.py", "r") as f:
    text = f.read()

# I will just write a function to fix get_text("SOME_STRING, self.config.get("app_language", "en"))") -> get_text("SOME_STRING", self.config.get("app_language", "en"))
text = re.sub(r'get_text\("([^"]+), self\.config\.get\("app_language", "en"\)"\)', r'get_text("\1", self.config.get("app_language", "en"))', text)

with open("settings_dialog.py", "w") as f:
    f.write(text)
