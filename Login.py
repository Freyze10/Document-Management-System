"""
Sign in / Sign up / Forgot password  -  one window, same two-panel layout as the AR System login:

    +-----------------------+--------------------------------------+
    |   [logo]              |   Sign In                            |
    |   Document Management |   Enter your username and password   |
    |   System              |                                      |
    |   ...                 |   Username  [______________]         |
    |                       |   Password  [______________]         |
    |   MASTERBATCH         |   [ ] Show password  Forgot password?|
    |   PHILIPPINES INC.    |   [          Sign In          ]      |
    +-----------------------+--------------------------------------+

* Sign Up refuses a username that already exists (not case sensitive).
* Forgot password: type the username, choose a new password. No other check (as requested).
* Needs two functions in db_con:  username_exists(username)  and  update_password(username, hashed)
  -> see db_users.py
"""
import sys
import hashlib

from PyQt6.QtCore import Qt
from PyQt6.QtGui import QIcon
from PyQt6.QtWidgets import (QApplication, QMainWindow, QVBoxLayout, QHBoxLayout, QWidget, QLineEdit,
                             QPushButton, QLabel, QStackedWidget, QFrame, QCheckBox)

from db import db_con, db_dr
from alert import window_alert
import Main
from utils import abs_path

PAGE_LOGIN, PAGE_SIGNUP, PAGE_RESET = 0, 1, 2

AUTH_QSS = """
    QMainWindow { background-color: #ffffff; }
    QWidget { font-family: 'Segoe UI', 'Inter', sans-serif; }

    /* left brand panel */
    QFrame#BrandPanel {
        background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #0f2a43, stop:1 #17608a);
    }
    QLabel#BrandLogo { background-color: #ffffff; border-radius: 20px; }
    QLabel#BrandTitle { color: #ffffff; font-size: 26px; font-weight: 700; }
    QLabel#BrandText { color: #cfe3f3; font-size: 14px; }
    QLabel#BrandFooter { color: #8fb6d4; font-size: 11px; font-weight: 600; }

    /* right form panel */
    QFrame#FormPanel { background-color: #ffffff; }
    QLabel#PageTitle { color: #0f2a43; font-size: 28px; font-weight: 700; }
    QLabel#PageSubtitle { color: #64748b; font-size: 13px; }
    QLabel#FieldLabel { color: #475569; font-size: 12px; font-weight: 600; }
    QLabel#FooterText { color: #64748b; font-size: 13px; }

    QLineEdit#AuthInput {
        font-size: 14px;
        padding: 8px 12px;
        border: 1px solid #cbd5e1;
        border-radius: 8px;
        background-color: #ffffff;
        color: #0f172a;
        min-height: 24px;
    }
    QLineEdit#AuthInput:hover { border: 1px solid #94a3b8; }
    QLineEdit#AuthInput:focus { border: 1px solid #0d9488; background-color: #f8fffe; }

    QPushButton#PrimaryButton {
        background-color: #0d9488;
        color: #ffffff;
        font-size: 15px;
        font-weight: 600;
        border: none;
        border-radius: 8px;
        min-height: 46px;
    }
    QPushButton#PrimaryButton:hover { background-color: #0f766e; }
    QPushButton#PrimaryButton:pressed { background-color: #115e59; }

    QPushButton#LinkButton {
        background-color: transparent;
        color: #0d9488;
        font-size: 13px;
        font-weight: 600;
        border: none;
        padding: 2px 0px;
    }
    QPushButton#LinkButton:hover { color: #0f766e; }

    QCheckBox { color: #475569; font-size: 12px; spacing: 6px; }

    QLabel#AuthMessage { border-radius: 8px; padding: 9px 12px; font-size: 13px; }
    QLabel#AuthMessage[kind="error"] { background-color: #fef2f2; color: #b91c1c; border: 1px solid #fecaca; }
    QLabel#AuthMessage[kind="success"] { background-color: #ecfdf5; color: #047857; border: 1px solid #a7f3d0; }
"""


class AuthWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Document Management System - Sign In")
        self.setWindowIcon(QIcon(abs_path.resource("img/icon.ico")))
        self.setFixedSize(860, 500)
        db_con.create_tables()
        db_dr.create_delivery_legacy_tables()

        central = QWidget()
        root = QHBoxLayout(central)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)
        root.addWidget(self._build_brand_panel())
        root.addWidget(self._build_form_panel(), 1)
        self.setCentralWidget(central)
        self.setStyleSheet(AUTH_QSS)

        # where each page puts its message and its cursor
        self._messages = {PAGE_LOGIN: self.login_message, PAGE_SIGNUP: self.signup_message,
                          PAGE_RESET: self.reset_message}
        self._first_input = {PAGE_LOGIN: self.login_username_input, PAGE_SIGNUP: self.signup_username_input,
                             PAGE_RESET: self.reset_username_input}
        self.login_username_input.setFocus()

    # ------------------------------------------------------------------
    # layout
    # ------------------------------------------------------------------
    def _build_brand_panel(self):
        panel = QFrame()
        panel.setObjectName("BrandPanel")
        panel.setFixedWidth(340)
        layout = QVBoxLayout(panel)
        layout.setContentsMargins(36, 48, 36, 36)
        layout.setSpacing(10)

        logo = QLabel()
        logo.setObjectName("BrandLogo")
        logo.setFixedSize(96, 96)
        logo.setAlignment(Qt.AlignmentFlag.AlignCenter)
        logo.setPixmap(QIcon(abs_path.resource("img/logo.png")).pixmap(72, 72))
        layout.addWidget(logo, 0, Qt.AlignmentFlag.AlignLeft)
        layout.addSpacing(14)

        title = QLabel("Document\nManagement\nSystem")
        title.setObjectName("BrandTitle")
        text = QLabel("Create, manage and print your\ncompany documents in one place.")
        text.setObjectName("BrandText")
        layout.addWidget(title)
        layout.addWidget(text)

        layout.addStretch(1)
        footer = QLabel("MASTERBATCH PHILIPPINES INCORPORATED")
        footer.setObjectName("BrandFooter")
        footer.setWordWrap(True)
        layout.addWidget(footer)
        return panel

    def _build_form_panel(self):
        panel = QFrame()
        panel.setObjectName("FormPanel")
        layout = QVBoxLayout(panel)
        layout.setContentsMargins(56, 40, 56, 32)

        self.stack = QStackedWidget()
        self.stack.addWidget(self._build_login_page())      # PAGE_LOGIN
        self.stack.addWidget(self._build_signup_page())     # PAGE_SIGNUP
        self.stack.addWidget(self._build_reset_page())      # PAGE_RESET
        layout.addWidget(self.stack, 1)
        return panel

    # -- small builders -------------------------------------------------
    def _new_page(self, title, subtitle):
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(12)
        t = QLabel(title)
        t.setObjectName("PageTitle")
        s = QLabel(subtitle)
        s.setObjectName("PageSubtitle")
        s.setWordWrap(True)
        layout.addWidget(t)
        layout.addWidget(s)
        layout.addSpacing(10)
        return page, layout

    @staticmethod
    def _input(placeholder, password=False):
        edit = QLineEdit()
        edit.setObjectName("AuthInput")
        edit.setPlaceholderText(placeholder)
        if password:
            edit.setEchoMode(QLineEdit.EchoMode.Password)
        return edit

    @staticmethod
    def _field(caption, widget):
        box = QVBoxLayout()
        box.setSpacing(4)
        lbl = QLabel(caption)
        lbl.setObjectName("FieldLabel")
        box.addWidget(lbl)
        box.addWidget(widget)
        return box

    @staticmethod
    def _message_label():
        lbl = QLabel("")
        lbl.setObjectName("AuthMessage")
        lbl.setWordWrap(True)
        lbl.hide()
        return lbl

    @staticmethod
    def _primary(text):
        btn = QPushButton(text)
        btn.setObjectName("PrimaryButton")
        btn.setMinimumHeight(46)
        btn.setDefault(True)
        btn.setCursor(Qt.CursorShape.PointingHandCursor)
        return btn

    @staticmethod
    def _link(text):
        btn = QPushButton(text)
        btn.setObjectName("LinkButton")
        btn.setFlat(True)
        btn.setCursor(Qt.CursorShape.PointingHandCursor)
        return btn

    @staticmethod
    def _show_password_box(*edits):
        box = QCheckBox("Show password")
        box.setCursor(Qt.CursorShape.PointingHandCursor)

        def toggle(show):
            for e in edits:
                e.setEchoMode(QLineEdit.EchoMode.Normal if show else QLineEdit.EchoMode.Password)

        box.toggled.connect(toggle)
        return box

    def _bottom_row(self, question, link_text, page):
        row = QHBoxLayout()
        row.addStretch(1)
        label = QLabel(question)
        label.setObjectName("FooterText")
        link = self._link(link_text)
        link.clicked.connect(lambda: self._go(page))
        row.addWidget(label)
        row.addWidget(link)
        row.addStretch(1)
        return row

    # -- pages ----------------------------------------------------------
    def _build_login_page(self):
        page, lay = self._new_page("Sign In", "Enter your username and password to continue")

        self.login_username_input = self._input("Username")
        self.login_password_input = self._input("Password", password=True)
        lay.addLayout(self._field("Username", self.login_username_input))
        lay.addLayout(self._field("Password", self.login_password_input))

        row = QHBoxLayout()
        row.addWidget(self._show_password_box(self.login_password_input))
        row.addStretch(1)
        forgot = self._link("Forgot password?")
        forgot.clicked.connect(lambda: self._go(PAGE_RESET))
        row.addWidget(forgot)
        lay.addLayout(row)

        self.login_message = self._message_label()
        lay.addWidget(self.login_message)
        lay.addSpacing(4)

        self.login_btn = self._primary("Sign In")
        self.login_btn.clicked.connect(self.handle_login)
        lay.addWidget(self.login_btn)

        lay.addStretch(1)
        lay.addLayout(self._bottom_row("Don't have an account?", "Create an account", PAGE_SIGNUP))

        self.login_username_input.returnPressed.connect(self.login_password_input.setFocus)
        self.login_password_input.returnPressed.connect(self.handle_login)
        return page

    def _build_signup_page(self):
        page, lay = self._new_page("Create Account", "Choose a username and a password")

        self.signup_username_input = self._input("Username")
        self.signup_password_input = self._input("Password", password=True)
        self.signup_confirm_password_input = self._input("Confirm password", password=True)
        lay.addLayout(self._field("Username", self.signup_username_input))
        lay.addLayout(self._field("Password", self.signup_password_input))
        lay.addLayout(self._field("Confirm Password", self.signup_confirm_password_input))

        row = QHBoxLayout()
        row.addWidget(self._show_password_box(self.signup_password_input, self.signup_confirm_password_input))
        row.addStretch(1)
        lay.addLayout(row)

        self.signup_message = self._message_label()
        lay.addWidget(self.signup_message)
        lay.addSpacing(4)

        self.signup_btn = self._primary("Create Account")
        self.signup_btn.clicked.connect(self.handle_signup)
        lay.addWidget(self.signup_btn)

        lay.addStretch(1)
        lay.addLayout(self._bottom_row("Already have an account?", "Sign in", PAGE_LOGIN))

        self.signup_username_input.returnPressed.connect(self.signup_password_input.setFocus)
        self.signup_password_input.returnPressed.connect(self.signup_confirm_password_input.setFocus)
        self.signup_confirm_password_input.returnPressed.connect(self.handle_signup)
        return page

    def _build_reset_page(self):
        page, lay = self._new_page("Forgot Password", "Type your username and choose a new password")

        self.reset_username_input = self._input("Username")
        self.reset_password_input = self._input("New password", password=True)
        self.reset_confirm_input = self._input("Confirm new password", password=True)
        lay.addLayout(self._field("Username", self.reset_username_input))
        lay.addLayout(self._field("New Password", self.reset_password_input))
        lay.addLayout(self._field("Confirm New Password", self.reset_confirm_input))

        row = QHBoxLayout()
        row.addWidget(self._show_password_box(self.reset_password_input, self.reset_confirm_input))
        row.addStretch(1)
        lay.addLayout(row)

        self.reset_message = self._message_label()
        lay.addWidget(self.reset_message)
        lay.addSpacing(4)

        self.reset_btn = self._primary("Reset Password")
        self.reset_btn.clicked.connect(self.handle_reset_password)
        lay.addWidget(self.reset_btn)

        lay.addStretch(1)
        lay.addLayout(self._bottom_row("Remembered it?", "Back to sign in", PAGE_LOGIN))

        self.reset_username_input.returnPressed.connect(self.reset_password_input.setFocus)
        self.reset_password_input.returnPressed.connect(self.reset_confirm_input.setFocus)
        self.reset_confirm_input.returnPressed.connect(self.handle_reset_password)
        return page

    # ------------------------------------------------------------------
    # helpers
    # ------------------------------------------------------------------
    @staticmethod
    def _show_message(label, text, kind="error"):
        label.setProperty("kind", kind)
        label.style().unpolish(label)
        label.style().polish(label)
        label.setText(text)
        label.show()

    def _go(self, page, message=None, kind="success"):
        """Show a page; optionally with a message on it. The cursor goes to its first box."""
        for lbl in self._messages.values():
            lbl.hide()
        self.stack.setCurrentIndex(page)
        if message:
            self._show_message(self._messages[page], message, kind)
        self._first_input[page].setFocus()

    def hash_password(self, password):
        return hashlib.sha256(password.encode()).hexdigest()

    # ------------------------------------------------------------------
    # actions
    # ------------------------------------------------------------------
    def handle_login(self):
        try:
            username = self.login_username_input.text().strip()
            password = self.login_password_input.text().strip()

            if not username or not password:
                self._show_message(self.login_message, "Please enter your username and password.")
                return

            user = db_con.authenticate_user(username, self.hash_password(password))
            if user:
                self.close()
                self.main_window = Main.MainWindow(username=username)
                self.main_window.setWindowTitle("Document Management System")
                self.main_window.setWindowIcon(QIcon(abs_path.resource("img/icon.ico")))
                self.main_window.resize(1000, 800)
                self.main_window.showMaximized()
            else:
                self._show_message(self.login_message, "Invalid username or password.")
                self.login_password_input.clear()
                self.login_password_input.setFocus()
        except Exception as e:
            window_alert.show_message(self, "Unexpected Error", f"An error occurred: {str(e)}", icon_type="critical")

    def handle_signup(self):
        try:
            username = self.signup_username_input.text().strip()
            password = self.signup_password_input.text().strip()
            confirm_password = self.signup_confirm_password_input.text().strip()

            if not all([username, password, confirm_password]):
                self._show_message(self.signup_message, "Please fill in all fields.")
                return
            if password != confirm_password:
                self._show_message(self.signup_message, "Passwords do not match.")
                return
            if db_con.username_exists(username):
                self._show_message(self.signup_message,
                                   f'The username "{username}" is already taken. Please choose another one.')
                self.signup_username_input.setFocus()
                self.signup_username_input.selectAll()
                return

            try:
                db_con.register_user(username, self.hash_password(password))
            except ValueError as e:                       # e.g. register_user itself refuses a duplicate
                self._show_message(self.signup_message, str(e))
                return
            except Exception as e:
                self._show_message(self.signup_message, f"Failed to register: {str(e)}")
                return

            for edit in (self.signup_username_input, self.signup_password_input,
                         self.signup_confirm_password_input):
                edit.clear()
            self.login_username_input.setText(username)
            self.login_password_input.clear()
            self._go(PAGE_LOGIN, "Account created. Please sign in.")
            self.login_password_input.setFocus()
        except Exception as e:
            window_alert.show_message(self, "Unexpected Error", f"An error occurred: {str(e)}", icon_type="critical")

    def handle_reset_password(self):
        """Forgot password: username + new password, nothing else is asked."""
        try:
            username = self.reset_username_input.text().strip()
            password = self.reset_password_input.text().strip()
            confirm_password = self.reset_confirm_input.text().strip()

            if not all([username, password, confirm_password]):
                self._show_message(self.reset_message, "Please fill in all fields.")
                return
            if password != confirm_password:
                self._show_message(self.reset_message, "Passwords do not match.")
                return
            if not db_con.username_exists(username):
                self._show_message(self.reset_message, "No account was found with that username.")
                self.reset_username_input.setFocus()
                self.reset_username_input.selectAll()
                return

            if not db_con.update_password(username, self.hash_password(password)):
                self._show_message(self.reset_message, "The password could not be changed. Please try again.")
                return

            for edit in (self.reset_username_input, self.reset_password_input, self.reset_confirm_input):
                edit.clear()
            self.login_username_input.setText(username)
            self.login_password_input.clear()
            self._go(PAGE_LOGIN, "Password changed. Please sign in with your new password.")
            self.login_password_input.setFocus()
        except Exception as e:
            window_alert.show_message(self, "Unexpected Error", f"An error occurred: {str(e)}", icon_type="critical")


def main():
    app = QApplication(sys.argv)
    window = AuthWindow()
    window.show()
    sys.exit(app.exec())


if __name__ == '__main__':
    main()