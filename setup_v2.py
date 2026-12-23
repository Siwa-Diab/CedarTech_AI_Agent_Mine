from pathlib import Path
import secrets
from dotenv import load_dotenv
from enterprise import provision
p=Path('.env'); text=p.read_text() if p.exists() else ''
if 'CEDARTECH_SESSION_SECRET=' not in text: text+='\nCEDARTECH_SESSION_SECRET='+secrets.token_hex(32)+'\n'
if 'CEDARTECH_SECURE_MODE=' not in text: text+='\nCEDARTECH_SECURE_MODE=1\n'
if 'CEDARTECH_CIRCUIT_BREAKER=' not in text: text+='CEDARTECH_CIRCUIT_BREAKER=1\n'
p.write_text(text);load_dotenv(override=True);provision()
