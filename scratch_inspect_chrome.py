import json
import os
from pathlib import Path

local_app_data = Path(os.environ['LOCALAPPDATA']) / 'Google' / 'Chrome' / 'User Data'
local_state_file = local_app_data / 'Local State'

with open(local_state_file, 'r', encoding='utf-8') as f:
    data = json.load(f)

profiles = data.get('profile', {}).get('info_cache', {})
print("Profiles in Local State:")
for folder, pinfo in profiles.items():
    name = pinfo.get("name")
    gaia = pinfo.get("gaia_name")
    user = pinfo.get("user_name")
    print(f"  Folder: {folder} | Name: {name} | Gaia: {gaia} | User: {user}")

print("profile.last_used:", data.get('profile', {}).get('last_used'))
print("browser.show_profile_picker_on_startup:", data.get('browser', {}).get('show_profile_picker_on_startup'))
