"""Renders each installer page to PNGs (no install actions)."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'installer'))
from PyQt6.QtWidgets import QApplication
from shdark import app as A, core

out = sys.argv[1]
qa = QApplication([])
qa.setStyleSheet(A.QSS.replace('CHECK', core.resource('assets', 'check.svg').replace(os.sep, '/')))
w = A.Installer()
w.show()
qa.processEvents()
for name in ('welcome', 'options', 'version', 'work', 'apply', 'done'):
    if name == 'work':
        w.work_text.setText('Copying the theme')
        w.bar.setValue(35)
    if name == 'done':
        w.done_title.setText('SH Dark is ready')
        w.done_text.setText('Restart to finish the Control Panel.')
    w.show_page(name)
    qa.processEvents()
    w.grab().save(os.path.join(out, 'page-%s.png' % name))
