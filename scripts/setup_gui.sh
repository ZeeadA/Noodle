#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
if [[ $EUID == 0 ]]; then echo 'Run setup as your normal user.'; exit 1; fi
if ! /usr/bin/python3 -c 'from PySide6 import QtWidgets' >/dev/null 2>&1; then
    sudo dnf install -y python3-pyside6
fi
/usr/bin/python3 -c 'from PySide6 import QtCore, QtGui, QtWidgets'
chmod +x start-gui.sh
/usr/bin/python3 - <<'PY2'
from pathlib import Path
import os
root=Path.cwd()
base=Path(os.environ.get('XDG_DATA_HOME',str(Path.home()/'.local/share')))
apps=base/'applications'; apps.mkdir(parents=True,exist_ok=True)
# Desktop entry Exec uses double-quote escaping and literal percent doubling.
exe=str(root/'start-gui.sh').replace('\\','\\\\').replace('"','\\"').replace('$','\\$').replace('`','\\`').replace('%','%%')
icon=str(root/'interface/noodle.svg')
entry='[Desktop Entry]\nType=Application\nName=Noodle\nComment=Local AI assistant\nExec="'+exe+'"\nIcon='+icon+'\nTerminal=false\nCategories=Utility;\nStartupNotify=true\n'
path=apps/'noodle.desktop'; tmp=apps/'noodle.desktop.tmp'; tmp.write_text(entry); tmp.replace(path)
print('Installed KDE application launcher:',path)
PY2
if command -v kbuildsycoca6 >/dev/null; then kbuildsycoca6 >/dev/null 2>&1 || true; fi
echo 'Open the KDE application menu and search Noodle.'
