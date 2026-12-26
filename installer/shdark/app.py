"""SH Dark installer window."""
import ctypes
import logging
import os
import sys
import traceback

from PyQt6.QtCore import Qt, QThread, pyqtSignal, QUrl
from PyQt6.QtGui import QDesktopServices, QIcon, QPixmap, QFont
from PyQt6.QtWidgets import (QApplication, QButtonGroup, QCheckBox, QFileDialog, QHBoxLayout, QLabel, QProgressBar,
                             QPushButton, QRadioButton, QStackedWidget, QVBoxLayout, QWidget, QFrame)

from . import core

QSS = """
QWidget { background: #1E1E1E; color: #E6E6E6; font-family: 'Segoe UI'; font-size: 10pt; }
QLabel#title { font-size: 22pt; font-weight: 600; color: #FFFFFF; }
QLabel#subtitle { color: #9A9A9A; font-size: 10.5pt; }
QLabel#heading { font-size: 15pt; font-weight: 600; color: #FFFFFF; }
QLabel#muted { color: #9A9A9A; }
QFrame#card { background: #292929; border-radius: 8px; }
QFrame#card QLabel, QFrame#card QCheckBox { background: transparent; }
QPushButton { background: #303030; border: none; border-radius: 6px; padding: 9px 22px; color: #E6E6E6; }
QPushButton:hover { background: #3A3A3A; }
QPushButton:pressed { background: #262626; }
QPushButton:disabled { background: #262626; color: #5E5E5E; }
QPushButton#primary { background: #2980B9; color: #FFFFFF; font-weight: 600; }
QPushButton#primary:hover { background: #3498DB; }
QPushButton#primary:pressed { background: #1F6391; }
QPushButton#primary:disabled { background: #1F4560; color: #8FA9BC; }
QPushButton#link { background: transparent; color: #3498DB; padding: 0; text-align: left; }
QPushButton#link:hover { color: #5DADE2; }
QCheckBox { spacing: 10px; font-size: 10.5pt; font-weight: 600; }
QCheckBox::indicator { width: 18px; height: 18px; border-radius: 4px; background: #1E1E1E; border: 1px solid #3A3A3A; }
QCheckBox::indicator:hover { border-color: #2980B9; }
QCheckBox::indicator:checked { background: #2980B9; border-color: #2980B9; image: url(CHECK); }
QRadioButton { spacing: 10px; font-size: 10.5pt; font-weight: 600; background: transparent; }
QRadioButton::indicator { width: 16px; height: 16px; border-radius: 9px; background: #1E1E1E; border: 1px solid #3A3A3A; }
QRadioButton::indicator:hover { border-color: #2980B9; }
QRadioButton::indicator:checked { width: 8px; height: 8px; border: 5px solid #2980B9; background: #FFFFFF; }
QWidget#plain { background: transparent; }
QLabel#warning { color: #E4684E; }
QProgressBar { background: #292929; border: none; border-radius: 4px; height: 8px; }
QProgressBar::chunk { background: #2980B9; border-radius: 4px; }
"""


class Worker(QThread):
    step = pyqtSignal(str, int)
    failed = pyqtSignal()
    ok = pyqtSignal()

    def __init__(self, steps):
        super().__init__()
        self.steps = steps

    def run(self):
        try:
            n = len(self.steps)
            for i, (text, fn) in enumerate(self.steps):
                self.step.emit(text, int(i * 100 / n))
                fn()
            self.step.emit('', 100)
            self.ok.emit()
        except Exception:
            logging.error(traceback.format_exc())
            self.failed.emit()


def label(text, name=None, wrap=True):
    lb = QLabel(text)
    if name:
        lb.setObjectName(name)
    lb.setWordWrap(wrap)
    return lb


def button(text, name=None, slot=None):
    b = QPushButton(text)
    if name:
        b.setObjectName(name)
    b.setCursor(Qt.CursorShape.PointingHandCursor)
    if slot:
        b.clicked.connect(slot)
    return b


def row(*widgets, stretch_first=True):
    h = QHBoxLayout()
    h.setSpacing(10)
    if stretch_first:
        h.addStretch(1)
    for w in widgets:
        h.addWidget(w)
    if not stretch_first:
        h.addStretch(1)
    return h


class Page(QWidget):
    def __init__(self):
        super().__init__()
        self.v = QVBoxLayout(self)
        self.v.setContentsMargins(36, 30, 36, 28)
        self.v.setSpacing(12)


class Installer(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle('SH Dark')
        self.setWindowIcon(QIcon(core.resource('assets', 'icon.png')))
        self.setFixedSize(720, 470)
        self.cursor_src = None
        self.mode = 'install'
        self.stack = QStackedWidget(self)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.addWidget(self.stack)
        self.pages = {}
        for name in ('welcome', 'version', 'options', 'work', 'apply', 'done', 'uninstall'):
            p = getattr(self, 'page_' + name)()
            self.pages[name] = p
            self.stack.addWidget(p)
        self.show_page('uninstall' if '--uninstall' in sys.argv else 'welcome')

    def show_page(self, name):
        self.stack.setCurrentWidget(self.pages[name])

    # ------------------------------------------------------------ pages
    def page_welcome(self):
        p = Page()
        top = QHBoxLayout()
        icon = QLabel()
        icon.setPixmap(QPixmap(core.resource('assets', 'icon.png')).scaled(
            64, 64, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation))
        top.addWidget(icon)
        titles = QVBoxLayout()
        titles.setSpacing(0)
        titles.addWidget(label('SH Dark', 'title'))
        titles.addWidget(label('A clean dark theme for Windows 10 and 11.', 'subtitle', wrap=False))
        top.addLayout(titles)
        top.addStretch(1)
        p.v.addLayout(top)
        p.v.addSpacing(6)

        preview = QLabel()
        pm = QPixmap(core.resource('assets', 'preview.png'))
        if not pm.isNull():
            preview.setPixmap(pm.scaled(648, 230, Qt.AspectRatioMode.KeepAspectRatio,
                                        Qt.TransformationMode.SmoothTransformation))
        preview.setAlignment(Qt.AlignmentFlag.AlignCenter)
        p.v.addWidget(preview, 1)

        self.block = QFrame()
        self.block.setObjectName('card')
        bl = QVBoxLayout(self.block)
        bl.setContentsMargins(16, 12, 16, 12)
        if not core.supported():
            bl.addWidget(label('SH Dark is made for Windows 10 and 11.'))
        else:
            self.block.hide()
        p.v.addWidget(self.block)

        b_un = button('Uninstall', slot=lambda: self.show_page('uninstall'))
        b_un.setVisible(core.installed())
        b_in = button('Install', 'primary', lambda: self.show_page('options'))
        b_in.setEnabled(core.supported())
        p.v.addLayout(row(b_un, b_in))
        return p

    def page_version(self):
        p = Page()
        p.v.addWidget(label('Which Windows are you on?', 'heading'))
        p.v.addSpacing(4)
        self.detected = core.detected_edition()
        self.editions = {}
        group = QButtonGroup(self)
        for key in core.EDITIONS:
            card = QFrame(); card.setObjectName('card')
            c = QVBoxLayout(card); c.setContentsMargins(16, 14, 16, 14); c.setSpacing(4)
            radio = QRadioButton('Windows ' + key)
            radio.setChecked(key == self.detected)
            group.addButton(radio)
            c.addWidget(radio)
            c.addWidget(label('This is what your PC is running.' if key == self.detected
                              else 'Only for PCs running Windows %s.' % key, 'muted'))
            p.v.addWidget(card)
            self.editions[key] = radio
        self.version_warning = label('', 'warning')
        p.v.addWidget(self.version_warning)
        p.v.addStretch(1)
        self.b_version = button('Install', 'primary', self.start_install)
        p.v.addLayout(row(button('Back', slot=lambda: self.show_page('options')), self.b_version))
        for radio in self.editions.values():
            radio.toggled.connect(self.update_version)
        self.update_version()
        return p

    def page_options(self):
        p = Page()
        p.v.addWidget(label('What do you want to install?', 'heading'))
        p.v.addSpacing(4)

        self.secureux = core.secureux_installed()
        card1 = QFrame(); card1.setObjectName('card')
        c1 = QVBoxLayout(card1); c1.setContentsMargins(16, 14, 16, 14); c1.setSpacing(4)
        self.opt_theme = QCheckBox('Theme')
        self.opt_theme.setChecked(True)
        c1.addWidget(self.opt_theme)
        c1.addWidget(label('Dark File Explorer, Control Panel, menus, dialogs and classic apps.', 'muted'))
        self.need_secureux = QWidget(); self.need_secureux.setObjectName('plain')
        n = QHBoxLayout(self.need_secureux); n.setContentsMargins(0, 4, 0, 0); n.setSpacing(14)
        n.addWidget(label('Needs SecureUxTheme. Install it, restart, then open this again.', 'warning', wrap=False))
        n.addWidget(button('Get SecureUxTheme', 'link', lambda: QDesktopServices.openUrl(QUrl(core.SECUREUX_PAGE))))
        n.addStretch(1)
        c1.addWidget(self.need_secureux)
        self.panel_box = QWidget(); self.panel_box.setObjectName('plain')
        b = QVBoxLayout(self.panel_box); b.setContentsMargins(28, 8, 0, 0); b.setSpacing(4)
        self.opt_panels = QCheckBox('Dark Control Panel')
        self.opt_panels.setChecked(True)
        b.addWidget(self.opt_panels)
        b.addWidget(label('Also darkens the areas Windows keeps white. Takes effect after a restart.', 'muted'))
        c1.addWidget(self.panel_box)
        p.v.addWidget(card1)

        card2 = QFrame(); card2.setObjectName('card')
        c2 = QVBoxLayout(card2); c2.setContentsMargins(16, 14, 16, 14); c2.setSpacing(4)
        self.opt_cursors = QCheckBox('Cursors')
        for box in (self.opt_theme, self.opt_cursors):
            box.toggled.connect(self.update_options)
        c2.addWidget(self.opt_cursors)
        c2.addWidget(label('Uses the Windows 11 Cursors Concept (Dark) pack by JepriCreations, recolored to match.', 'muted'))
        self.pack_label = label('', 'muted')
        self.pack_btn = button('Choose pack…', slot=self.choose_pack)
        get = button('Get the pack', 'link', lambda: QDesktopServices.openUrl(QUrl(core.CURSOR_PAGE)))
        h = QHBoxLayout(); h.setSpacing(14)
        h.addWidget(self.pack_btn); h.addWidget(get); h.addWidget(self.pack_label, 1)
        c2.addSpacing(6)
        c2.addLayout(h)
        p.v.addWidget(card2)
        p.v.addStretch(1)

        self.b_install = button('Install', 'primary', self.options_done)
        p.v.addLayout(row(button('Back', slot=lambda: self.show_page('welcome')), self.b_install))
        self.update_options()
        return p

    def page_work(self):
        p = Page()
        p.v.addStretch(1)
        self.work_title = label('Installing…', 'heading')
        p.v.addWidget(self.work_title)
        self.work_text = label('', 'muted')
        p.v.addWidget(self.work_text)
        self.bar = QProgressBar()
        self.bar.setTextVisible(False)
        self.bar.setFixedHeight(8)
        p.v.addWidget(self.bar)
        p.v.addStretch(2)
        return p

    def page_apply(self):
        p = Page()
        p.v.addWidget(label('Almost done', 'heading'))
        p.v.addWidget(label('Open Themes and click SH Dark. Then come back here and press Finish.', 'muted'))
        p.v.addSpacing(10)
        p.v.addLayout(row(button('Open Themes', 'primary', core.open_themes), stretch_first=False))
        p.v.addStretch(1)
        p.v.addLayout(row(button('Finish', slot=self.finish)))
        return p

    def page_done(self):
        p = Page()
        p.v.addStretch(1)
        self.done_title = label('', 'heading')
        self.done_text = label('', 'muted')
        p.v.addWidget(self.done_title)
        p.v.addWidget(self.done_text)
        p.v.addStretch(2)
        self.b_restart = button('Restart now', 'primary', core.restart)
        p.v.addLayout(row(button('Close', slot=self.close), self.b_restart))
        return p

    def page_uninstall(self):
        p = Page()
        p.v.addWidget(label('Uninstall', 'heading'))
        p.v.addWidget(label('Open Themes and pick another theme first, then press Remove.' if core.theme_installed()
                              else 'This removes the SH Dark cursors and goes back to the Windows ones.', 'muted'))
        p.v.addSpacing(10)
        if core.theme_installed():
            p.v.addLayout(row(button('Open Themes', slot=core.open_themes), stretch_first=False))
        p.v.addStretch(1)
        p.v.addLayout(row(button('Back', slot=lambda: self.show_page('welcome')),
                          button('Remove', 'primary', self.start_uninstall)))
        return p

    # ------------------------------------------------------------ actions
    def edition(self):
        return next(key for key, radio in self.editions.items() if radio.isChecked())

    def update_version(self):
        match = self.edition() == self.detected
        self.version_warning.setText('' if match else
                                     'Your PC is running Windows %s. The Windows %s files can leave windows unthemed '
                                     'or broken on it.' % (self.detected, self.edition()))
        self.b_version.setText('Install' if match else 'Use it anyway')

    def update_options(self):
        theme, cursors = self.opt_theme.isChecked(), self.opt_cursors.isChecked()
        self.need_secureux.setVisible(theme and not self.secureux)
        self.panel_box.setVisible(theme and self.secureux)
        self.pack_btn.setEnabled(cursors)
        self.b_install.setText('Next' if theme else 'Install')
        self.b_install.setEnabled((theme or cursors) and (self.secureux or not theme)
                                  and (self.cursor_src is not None or not cursors))

    def options_done(self):
        if self.opt_theme.isChecked():
            self.show_page('version')
        else:
            self.start_install()

    def choose_pack(self):
        path, _ = QFileDialog.getOpenFileName(self, 'Choose the cursor pack', os.path.expanduser('~\\Downloads'),
                                              'Cursor pack (*.zip)')
        if not path:
            return
        if core.cursor_pack_ok(path):
            self.cursor_src = path
            self.pack_label.setText(os.path.basename(path))
        else:
            self.cursor_src = None
            self.pack_label.setText("That isn't the right pack.")
        self.update_options()

    def run(self, title, steps, then):
        self.work_title.setText(title)
        self.bar.setValue(0)
        self.show_page('work')
        self.worker = Worker(steps)
        self.worker.step.connect(lambda t, v: (self.work_text.setText(t), self.bar.setValue(v)))
        self.worker.ok.connect(then)
        self.worker.failed.connect(self.failed)
        self.worker.start()

    def start_install(self):
        theme = self.opt_theme.isChecked()
        self.with_cursors = self.opt_cursors.isChecked()
        self.with_panels = theme and self.opt_panels.isChecked()
        edition = self.edition()
        steps = []
        if theme:
            steps.append(('Copying the theme', lambda: core.copy_theme(edition)))
        if self.with_cursors:
            steps.append(('Preparing cursors', lambda: core.install_cursors(self.cursor_src)))
        if theme:
            steps.append(('Creating the theme', lambda: core.write_theme_file(self.with_cursors)))
        else:
            steps.append(('Applying cursors', core.apply_cursors))
        if self.with_panels:
            steps.append(('Darkening the Control Panel', core.patch_panels))
        steps.append(('Finishing up', core.register_uninstall))
        self.run('Installing…', steps, (lambda: self.show_page('apply')) if theme else self.cursors_done)

    def cursors_done(self):
        self.done_title.setText('Your cursors are ready')
        self.done_text.setText('Enjoy.')
        self.b_restart.hide()
        self.show_page('done')

    def finish(self):
        try:
            core.finish(self.with_cursors)
        except Exception:
            logging.error(traceback.format_exc())
        self.done_title.setText('SH Dark is ready')
        self.done_text.setText('Restart to finish the Control Panel.' if self.with_panels else 'Enjoy.')
        self.b_restart.setVisible(self.with_panels)
        self.show_page('done')

    def start_uninstall(self):
        self.restored = False

        def restore():
            self.restored = core.restore_panels()
        steps = [('Resetting cursors', core.reset_cursors), ('Removing the files', core.remove_files), ('Restoring the Control Panel', restore),
                 ('Finishing up', core.unregister_uninstall)]

        def then():
            self.done_title.setText('SH Dark was removed')
            self.done_text.setText('Restart to finish.' if self.restored else '')
            self.b_restart.setVisible(self.restored)
            self.show_page('done')
        self.run('Removing…', steps, then)

    def failed(self):
        self.done_title.setText("Couldn't finish")
        self.done_text.setText('Please try again.')
        self.b_restart.hide()
        self.show_page('done')

    def showEvent(self, e):
        super().showEvent(e)
        try:  # dark title bar
            hwnd = int(self.winId())
            v = ctypes.c_int(1)
            for attr in (20, 19):
                if ctypes.windll.dwmapi.DwmSetWindowAttribute(hwnd, attr, ctypes.byref(v), 4) == 0:
                    break
        except Exception:
            pass


def main():
    os.makedirs(core.DATA, exist_ok=True)
    logging.basicConfig(filename=os.path.join(core.DATA, 'installer.log'), level=logging.INFO)
    app = QApplication([])
    app.setStyleSheet(QSS.replace('CHECK', core.resource('assets', 'check.svg').replace('\\', '/')))
    w = Installer()
    w.show()
    app.exec()
