import html
import threading
import time

from PyQt6.QtCore import Qt, QObject, QEvent, QTimer, QStringListModel, pyqtSignal
from PyQt6.QtGui import QAction, QFontMetrics, QKeySequence, QShortcut
from PyQt6.QtWidgets import (QVBoxLayout, QHBoxLayout, QLabel, QWidget, QLineEdit, QPushButton, QTextEdit,
                             QGroupBox, QGridLayout, QInputDialog, QSizePolicy, QButtonGroup, QCompleter, QStyle)

from alert import window_alert
from db import db_con
from utils import section2_ui
from utils import msds_defaults as D        # default values of the MB / DC sheet types
from utils.debounce import setup_finished_typing

current_msds_id = None  # Global variable to store the current MSDS ID
current_mode = D.DC     # sheet type of the form: D.MB or D.DC (the defaults follow it)
_loading = False        # True while a saved record is being loaded (then Appearance is NOT rebuilt from the trade name)

LABEL_W = 205           # px, label column of every card
FORM_MAX_W = 1120       # px, the form is centered and never wider than this

CUSTOMER_REFRESH_SECONDS = 60     # the customer list is re-read from the database at most this often

CUSTOMER_POPUP_QSS = """
    QListView { background-color: #ffffff; border: 1px solid #ced4da; border-radius: 6px;
                font-size: 13px; padding: 4px; outline: 0; }
    QListView::item { padding: 6px 10px; border-radius: 4px; color: #343a40; }
    QListView::item:hover { background-color: #e9f5ff; }
    QListView::item:selected { background-color: #007bff; color: #ffffff; }
"""

USUAL_TIP = "Usually changed for each product"
USUAL_CHIP = "background-color:#ffe066; color:#495057;"    # the yellow of the Word highlighter

# One stylesheet for the whole form (every section is a white "card" on the page background).
# Empty fields are marked with the dynamic property  class="empty_field",
# fields that usually change for every product with  usual="true".
FORM_STYLE = """
    QWidget#msdsForm { background: transparent; }
    QWidget { font-family: 'Segoe UI', 'Inter', sans-serif; font-size: 13px; color: #343a40; }

    QLabel { font-size: 13px; font-weight: 600; color: #495057; background: transparent; }
    QLabel#mainHeader { font-size: 26px; font-weight: 700; color: #1f3a5f; }
    QLabel#subHeader { font-size: 13px; font-weight: 400; color: #6c757d; }

    QLineEdit, QTextEdit {
        font-size: 13px;
        padding: 6px 10px;
        border: 1px solid #ced4da;
        border-radius: 6px;
        background-color: #ffffff;
        min-height: 22px;
        selection-background-color: #aed6f1;
        color: #343a40;
    }
    QLineEdit:hover, QTextEdit:hover { border: 1px solid #adb5bd; }
    QLineEdit:focus, QTextEdit:focus { border: 1px solid #007bff; background-color: #f2f9ff; }
    QLineEdit[class="empty_field"], QTextEdit[class="empty_field"] {
        border: 1px solid #dc3545;
        background-color: #fff5f5;
    }
    QLineEdit[class="empty_field"]:focus, QTextEdit[class="empty_field"]:focus {
        border: 1px solid #dc3545;
        background-color: #fff0f0;
    }
    /* "usually changed for each product": yellow bar on the left (after the red / focus rules so it stays) */
    QLineEdit[usual="true"], QTextEdit[usual="true"] { border-left: 5px solid #f2c94c; }
    QLineEdit[usual="true"]:hover, QTextEdit[usual="true"]:hover { border-left: 5px solid #f2c94c; }
    QLineEdit[usual="true"]:focus, QTextEdit[usual="true"]:focus { border-left: 5px solid #f2c94c; }

    QGroupBox {
        font-size: 15px;
        font-weight: 700;
        color: #1f3a5f;
        background-color: #ffffff;
        border: 1px solid #dde3ea;
        border-radius: 10px;
        margin-top: 0px;
        padding-top: 42px;
    }
    QGroupBox::title {
        subcontrol-origin: padding;
        subcontrol-position: top left;
        left: 20px;
        top: 12px;
        padding: 0px;
        color: #1f3a5f;
    }

    /* MB | DC switch */
    QPushButton#modeButton {
        background-color: #ffffff;
        color: #495057;
        font-size: 14px;
        font-weight: 700;
        padding: 7px 28px;
        border: 1px solid #ced4da;
        min-width: 56px;
    }
    QPushButton#modeButton[segment="left"] { border-top-left-radius: 8px; border-bottom-left-radius: 8px; }
    QPushButton#modeButton[segment="right"] { border-top-right-radius: 8px; border-bottom-right-radius: 8px; border-left: none; }
    QPushButton#modeButton:hover { background-color: #f1f3f5; }
    QPushButton#modeButton:checked { background-color: #007bff; color: #ffffff; border: 1px solid #007bff; }
    QPushButton#modeButton[segment="right"]:checked { border-left: 1px solid #007bff; }

    QPushButton#resetButton {
        background-color: #ffffff;
        color: #495057;
        font-size: 13px;
        font-weight: 600;
        padding: 8px 18px;
        border: 1px solid #ced4da;
        border-radius: 8px;
        min-height: 22px;
    }
    QPushButton#resetButton:hover { background-color: #f1f3f5; border: 1px solid #868e96; }
    QPushButton#resetButton:pressed { background-color: #e9ecef; }

    /* Section 9 rows */
    QPushButton#actionButton, QPushButton#actionButton_delete {
        background-color: #ffffff;
        font-size: 12px;
        font-weight: 600;
        padding: 0px 10px;
        min-height: 32px;
        max-height: 32px;
        border-radius: 6px;
    }
    QPushButton#actionButton { color: #495057; border: 1px solid #ced4da; min-width: 32px; max-width: 32px; padding: 0px; }
    QPushButton#actionButton:hover { background-color: #e9ecef; }
    QPushButton#actionButton:disabled { color: #ced4da; background-color: #f8f9fa; }
    QPushButton#actionButton_delete { color: #dc3545; border: 1px solid #f1aeb5; min-width: 64px; }
    QPushButton#actionButton_delete:hover { background-color: #ffebeb; border: 1px solid #dc3545; }
    QPushButton#addPropertyButton {
        background-color: #ffffff;
        color: #007bff;
        font-size: 13px;
        font-weight: 600;
        padding: 6px 18px;
        border: 1px dashed #7ab3ef;
        border-radius: 6px;
        min-height: 22px;
    }
    QPushButton#addPropertyButton:hover { background-color: #e9f5ff; border: 1px solid #007bff; }
    QPushButton#printButton {
        background-color: #28a745;
        color: #ffffff;
        font-size: 15px;
        font-weight: 600;
        padding: 8px 24px;
        border: none;
        border-radius: 8px;
        min-height: 26px;
    }
    QPushButton#printButton:hover { background-color: #218838; }
    QPushButton#printButton:pressed { background-color: #1e7e34; }
    QPushButton#printButton:disabled { background-color: #94d3a2; color: #f8f9fa; }
    QLabel#propertyColon { font-weight: 700; color: #868e96; }
"""


# --------------------------------------------------------------------------
# helpers
# --------------------------------------------------------------------------
class _AutoHeight(QObject):
    """QTextEdit that is `min_lines` high when short, and grows with its text
    up to `max_lines` (then it scrolls)."""

    def __init__(self, edit, min_lines=2, max_lines=7):
        super().__init__(edit)
        self.edit, self.min_lines, self.max_lines = edit, min_lines, max_lines
        edit.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        edit.textChanged.connect(self.fit)
        edit.installEventFilter(self)

    def eventFilter(self, obj, ev):
        if ev.type() in (QEvent.Type.Resize, QEvent.Type.Show):
            QTimer.singleShot(0, self.fit)
        return False

    def fit(self):
        e = self.edit
        vw = e.viewport().width()
        if vw <= 20:  # not laid out yet; the Show event will call us again
            return
        doc = e.document()
        doc.setTextWidth(vw)
        line = QFontMetrics(e.font()).lineSpacing()
        margin = doc.documentMargin() * 2
        content = doc.size().height()
        lo = line * self.min_lines + margin
        hi = line * self.max_lines + margin
        chrome = max(e.height() - e.viewport().height(), 0)  # border + padding
        target = int(min(max(content, lo), hi) + chrome)
        if target != e.height():
            e.setFixedHeight(target)


class _ShowFromStart(QObject):
    """A one-line box that is not being edited shows the START of its text
    (instead of the end, which is where setText() leaves it)."""

    def __init__(self, edit):
        super().__init__(edit)
        self.edit = edit
        edit.textChanged.connect(self.reset)
        edit.installEventFilter(self)

    def reset(self, *_):
        if not self.edit.hasFocus():
            self.edit.setCursorPosition(0)

    def eventFilter(self, obj, ev):
        if ev.type() in (QEvent.Type.Show, QEvent.Type.Resize, QEvent.Type.FocusOut):
            QTimer.singleShot(0, self.reset)
        return False


def _wire(widget):
    """Validation (red border when empty) + auto-height for text boxes."""
    if isinstance(widget, QLineEdit):
        widget.textChanged.connect(lambda _t, w=widget: validate_field(w))
        if widget.property("_fromstart") is None:
            widget.setProperty("_fromstart", True)
            _ShowFromStart(widget)
    elif isinstance(widget, QTextEdit):
        widget.textChanged.connect(lambda w=widget: validate_field(w))
        if widget.property("_autoheight") is None:
            widget.setProperty("_autoheight", True)
            _AutoHeight(widget)


class _TradeNameFocus(QObject):
    """Tab (or shortcut) into the Trade Name box: the cursor goes to the END, nothing is selected,
    so the user simply keeps typing the color and product code after 'Masterbatch ' / 'Colorant '.
    (A mouse click keeps the clicked position.)"""

    def __init__(self, edit):
        super().__init__(edit)
        self.edit = edit
        edit.installEventFilter(self)

    def eventFilter(self, obj, ev):
        if ev.type() == QEvent.Type.FocusIn and ev.reason() != Qt.FocusReason.MouseFocusReason:
            QTimer.singleShot(0, self._to_end)
        return False

    def _to_end(self):
        e = self.edit
        if e.hasFocus():
            e.deselect()
            e.setCursorPosition(len(e.text()))


class _CustomerSuggest(QObject):
    """Customer Name = a free text box with a dropdown of the customers in tbl_customer.

    * typing shows the matching customers (anywhere in the name, any case) - the user can still type
      ANY name, nothing is forced to be in the list
    * the arrow at the right end (or the Down key) shows the whole list
    * the list is read from the database in a background thread, at start and again (at most every
      CUSTOMER_REFRESH_SECONDS) when the box gets focus, so new customers show up without restarting;
      if the database cannot be reached the last list stays in use"""

    _loaded = pyqtSignal(object)            # list of names, or None when the read failed

    def __init__(self, edit):
        super().__init__(edit)
        self.edit = edit
        self._last = 0.0
        self._busy = False

        self.model = QStringListModel(self)
        self.completer = QCompleter(self.model, edit)
        self.completer.setCaseSensitivity(Qt.CaseSensitivity.CaseInsensitive)
        self.completer.setFilterMode(Qt.MatchFlag.MatchContains)
        self.completer.setCompletionMode(QCompleter.CompletionMode.PopupCompletion)
        self.completer.setMaxVisibleItems(12)
        self.completer.popup().setStyleSheet(CUSTOMER_POPUP_QSS)
        edit.setCompleter(self.completer)

        arrow = QAction(edit.style().standardIcon(QStyle.StandardPixmap.SP_ArrowDown), "Show all customers", edit)
        arrow.setToolTip("Show all customers")
        arrow.triggered.connect(self.show_all)
        edit.addAction(arrow, QLineEdit.ActionPosition.TrailingPosition)

        self._loaded.connect(self._apply)
        edit.installEventFilter(self)
        self.refresh(force=True)

    # -- list ---------------------------------------------------------------
    def refresh(self, force=False):
        if self._busy or (not force and time.monotonic() - self._last < CUSTOMER_REFRESH_SECONDS):
            return
        self._busy = True
        threading.Thread(target=self._read, name="customer-list", daemon=True).start()

    def _read(self):                         # background thread: only touches the database
        try:
            names = db_con.get_all_msds_customers()
        except Exception:
            names = None
        self._loaded.emit(names)

    def _apply(self, names):                 # GUI thread
        self._busy = False
        self._last = time.monotonic()        # also after a failure: no hammering while the server is down
        if names is None:
            return
        clean = sorted({str(n).strip() for n in names if n and str(n).strip()}, key=str.lower)
        self.model.setStringList(clean)

    # -- dropdown -------------------------------------------------------------
    def show_all(self):
        self.refresh()
        self.edit.setFocus()
        self.completer.setCompletionPrefix("")
        self.completer.complete()

    def eventFilter(self, obj, ev):
        if ev.type() == QEvent.Type.FocusIn:
            self.refresh()                   # picks up customers added since the last read
        elif ev.type() == QEvent.Type.KeyPress and ev.key() == Qt.Key.Key_Down and not self.completer.popup().isVisible():
            self.show_all()
            return True
        return False


def _apply_appearance(self):
    """Section 9 'Appearance' = color words of the Trade Name + 'pellet form' (MB) / 'powder form' (DC).
    Trade Name 'Masterbatch Red RA6804E' -> 'Red pellet form'.  No color typed yet -> the plain default."""
    if _loading:
        return
    value = D.appearance_from_trade_name(current_mode, self.trade_label_input.text())
    for name_edit, value_edit in getattr(self, "physical_property_rows", []):
        if name_edit.text().strip().lower() == "appearance":
            if value is None:
                value = dict((n.lower(), v) for n, v in D.section9_defaults(current_mode)).get("appearance", "")
            if value_edit.text() != value:
                value_edit.setText(value)
            break


def _fit_stack(stack):
    """A QStackedLayout is as tall as its tallest page. Make the hidden pages
    ignore their height so the card shrinks when the short page is shown."""
    cur = stack.currentIndex()
    for i in range(stack.count()):
        w = stack.widget(i)
        pol = w.sizePolicy()
        pol.setVerticalPolicy(QSizePolicy.Policy.Preferred if i == cur else QSizePolicy.Policy.Ignored)
        w.setSizePolicy(pol)
    stack.invalidate()


def _get_text(widget):
    return widget.toPlainText() if isinstance(widget, QTextEdit) else widget.text()


def _set_text(widget, text):
    if isinstance(widget, QTextEdit):
        widget.setPlainText(text)
    else:
        widget.setText(text)


def _set_usual(widget, on, force=False):
    """Mark a box as 'usually changed for each product' (yellow bar + yellow label)."""
    if widget is None:
        return
    if not force and bool(widget.property("usual")) == on:
        return
    widget.setProperty("usual", on)
    widget.setToolTip(USUAL_TIP if on else "")
    widget.style().unpolish(widget)
    widget.style().polish(widget)
    label = getattr(widget, "_usual_label", None)
    if label is not None:
        text = html.escape(label._plain)
        label.setText(f'<span style="{USUAL_CHIP}">&nbsp;{text}&nbsp;</span>' if on else label._plain)


def _refresh_usual(self, force=False):
    for attr in D.USUAL_FIELDS:
        _set_usual(getattr(self, attr, None), True, force)
    for name_edit, value_edit in getattr(self, "physical_property_rows", []):
        _set_usual(value_edit, D.is_usual_section9(current_mode, name_edit.text()), force)


def _fill_grid(layout, fields):
    """label (left aligned, as wide as the longest label of the group)  |  field (same start for every row)"""
    layout.setHorizontalSpacing(12)
    layout.setVerticalSpacing(12)
    layout.setColumnStretch(1, 1)                       # the field takes all the remaining width
    for r, (label_text, widget) in enumerate(fields):
        if label_text:
            v = Qt.AlignmentFlag.AlignTop if isinstance(widget, QTextEdit) else Qt.AlignmentFlag.AlignVCenter
            lbl = QLabel(label_text)
            lbl._plain = label_text
            widget._usual_label = lbl                    # so the yellow marker can highlight the label too
            if isinstance(widget, QTextEdit):
                lbl.setContentsMargins(0, 8, 0, 0)       # line up with the first text line
            layout.addWidget(lbl, r, 0, Qt.AlignmentFlag.AlignLeft | v)
            layout.addWidget(widget, r, 1)
        else:  # no label: the box spans the whole row (like sections 5 and 6)
            layout.addWidget(widget, r, 0, 1, 2)
        _wire(widget)


def create_form_group(title, fields):
    group = QGroupBox(title)
    layout = QGridLayout(group)
    layout.setContentsMargins(20, 4, 20, 20)
    if len(fields) == 1 and fields[0][0] == "Details:":
        fields = [("", fields[0][1])]  # single box: the card title already says what it is
    _fill_grid(layout, fields)
    return group


def _page(fields):
    page = QWidget()
    layout = QGridLayout(page)
    layout.setContentsMargins(0, 0, 0, 0)
    _fill_grid(layout, fields)
    return page


# --------------------------------------------------------------------------
# sheet type (MB / DC)
# --------------------------------------------------------------------------
def _apply_placeholders(self):
    for attr, by_mode in D.PLACEHOLDERS.items():
        w = getattr(self, attr, None)
        if w is not None:
            w.setPlaceholderText(by_mode[current_mode])


def _sync_mode_ui(self, mode):
    """Make everything that DEPENDS on the sheet type match `mode` - without touching any value."""
    global current_mode
    current_mode = mode
    if hasattr(self, "mode_mb_button"):
        (self.mode_mb_button if mode == D.MB else self.mode_dc_button).setChecked(True)
        idx = 1 if mode == D.MB else 0           # MB: simplified Hazard / Storage, DC: detailed
        self.hazard_stacked_layout.setCurrentIndex(idx)
        self.handling_storage_stacked_layout.setCurrentIndex(idx)
    _apply_placeholders(self)
    _refresh_usual(self)


def set_mode(self, mode):
    """The user clicked MB or DC.
    Boxes that still hold the other type's default get the new default, boxes the user typed in keep
    their text (customer, trade name and the Section 2 breakdown are never touched)."""
    global current_mode
    if mode == current_mode:
        _sync_mode_ui(self, mode)
        return
    old = current_mode

    now = {attr: _get_text(getattr(self, attr)) for attr in D.defaults(mode) if getattr(self, attr, None) is not None}
    for attr, text in D.switch_values(now, old, mode).items():
        _set_text(getattr(self, attr), text)

    if hasattr(self, "physical_properties_layout"):
        rows = [(n.text(), v.text()) for n, v in self.physical_property_rows]
        _set_section9_rows(self, D.merge_section9(rows, old, mode))

    # Trade Name keeps what was typed, only its first word follows the sheet type
    trade = self.trade_label_input.text()
    swapped = D.swap_trade_prefix(trade, old, mode)
    if swapped != trade:
        self.trade_label_input.setText(swapped)

    _sync_mode_ui(self, mode)
    _apply_appearance(self)          # 'Red pellet form' <-> 'Red powder form'
    check_empty_fields(self)


def _mode_toggle(self):
    """[ MB | DC ] switch for the top of the form."""
    box = QVBoxLayout()
    box.setSpacing(4)
    caption = QLabel("Sheet type")
    caption.setObjectName("subHeader")
    row = QHBoxLayout()
    row.setSpacing(0)

    self.mode_mb_button = QPushButton("MB")
    self.mode_dc_button = QPushButton("DC")
    self.mode_group = QButtonGroup(self)
    self.mode_group.setExclusive(True)
    for btn, segment, mode, tip in (
            (self.mode_mb_button, "left", D.MB, "MB sheet: MB default values, simplified Hazard and Storage"),
            (self.mode_dc_button, "right", D.DC, "DC sheet: DC default values, detailed Hazard and Handling/Storage")):
        btn.setObjectName("modeButton")
        btn.setProperty("segment", segment)
        btn.setCheckable(True)
        btn.setCursor(Qt.CursorShape.PointingHandCursor)
        btn.setToolTip(tip)
        self.mode_group.addButton(btn)
        row.addWidget(btn)
        btn.clicked.connect(lambda _checked=False, m=mode: set_mode(self, m))   # clicks only, not setChecked()

    (self.mode_mb_button if current_mode == D.MB else self.mode_dc_button).setChecked(True)
    box.addWidget(caption)
    box.addLayout(row)
    return box


# --------------------------------------------------------------------------
# load / build
# --------------------------------------------------------------------------
def load_msds_details(self, msds_id):
    """Fill the form from a saved record (the saved values are shown as they are)."""
    global _loading
    _loading = True
    try:
        _load_msds_details(self, msds_id)
    finally:
        _loading = False

def _autofill_check(self):
    """800 ms after the user stops typing in Customer / Trade Name."""
    if current_msds_id is not None or _loading:
        return                                   # a saved record is open: never overwrite it
    customer = self.customer_name_input.text().strip()
    code = D.product_code_from_trade_name(self.trade_label_input.text())
    if not customer or not code:
        return
    key = (customer.lower(), code.lower())
    if key == getattr(self, "_autofill_key", None):
        return                                   # already looked up / filled for this customer + code
    try:
        msds_id = db_con.find_last_msds_id(customer, code)
    except Exception as e:
        print(f"[autofill] lookup failed: {e}")  # visible in the console instead of failing silently
        return
    self._autofill_key = key
    if msds_id is not None:
        _autofill_from_previous(self, msds_id)


def _autofill_from_previous(self, msds_id):
    """Copy a past record (every box, Section 2 and Section 9) into the form as a NEW entry.
    Customer and Trade Name stay as typed. Then tell the user."""
    global current_msds_id
    customer = self.customer_name_input.text()
    trade = self.trade_label_input.text()

    load_msds_details(self, msds_id)             # fills all boxes, section 2 and section 9
    copied_from = self.trade_label_input.text()  # Trade Name of the record that was copied

    current_msds_id = None                       # new record, not an edit of the old one
    self.btn_msds_submit.setText("Submit")
    if hasattr(self, "btn_msds_print"):
        self.btn_msds_print.setEnabled(False)

    # put back what the user typed, WITHOUT triggering the Appearance rebuild
    for widget, text in ((self.customer_name_input, customer), (self.trade_label_input, trade)):
        widget.blockSignals(True)
        widget.setText(text)
        widget.blockSignals(False)

    # Appearance: use the color typed in the trade name if there is one, otherwise keep the old record's value
    if D.appearance_from_trade_name(current_mode, trade) is not None:
        _apply_appearance(self)

    check_empty_fields(self)

    code = D.product_code_from_trade_name(trade)
    window_alert.show_message(
        self, "Fields Pre-filled",
        f"An existing sheet for this customer and product code was found:\n\n"
        f"Customer: {customer.strip()}\n"
        f"Product Code: {code}\n"
        f"Copied from: {copied_from}\n\n"
        "All fields, Section 2 and Section 9 were filled with its details.\n"
        "Please review them and change anything that is different for this product.",
        icon_type="info")

def _load_msds_details(self, msds_id):
    global current_msds_id
    current_msds_id = msds_id

    field_result = db_con.get_single_msds_data(msds_id)

    # inputs variable
    self.customer_name_input.setText(str(field_result[1]))
    self.trade_label_input.setText(str(field_result[2]))
    self.manufactured_label_input.setPlainText(str(field_result[6]))
    self.tel_label_input.setText(str(field_result[7]))
    self.facsimile_label_input.setText(str(field_result[8]))
    self.email_label_input.setText(str(field_result[9]))
    self.composition_input.setPlainText(str(field_result[10]))
    self.hazard_preliminaries_input.setText(str(field_result[11]))
    self.hazard_entry_route_input.setText(str(field_result[12]))
    self.hazard_symptoms_input.setText(str(field_result[13]))
    self.hazard_restrictive_condition_input.setText(str(field_result[14]))
    self.hazard_eyes_input.setText(str(field_result[15]))
    self.hazard_general_note_input.setText(str(field_result[16]))
    self.first_aid_inhalation_input.setText(str(field_result[17]))
    self.first_aid_eyes.setText(str(field_result[18]))
    self.first_aid_skin_input.setText(str(field_result[19]))
    self.first_aid_ingestion_input.setText(str(field_result[20]))
    self.fire_fighting_media_input.setPlainText(str(field_result[21]))
    self.accidental_release_input.setPlainText(str(field_result[22]))
    self.handling_input.setText(str(field_result[23]))
    self.msds_storage_input.setText(str(field_result[24]))
    self.exposure_control_input.setText(str(field_result[25]))
    self.respiratory_protection_input.setText(str(field_result[26]))
    self.hand_protection_input.setText(str(field_result[27]))
    self.eye_protection_input.setText(str(field_result[28]))
    self.skin_protection_input.setText(str(field_result[29]))
    self.stability_reactivity_input.setPlainText(str(field_result[30]))
    self.conditions_to_avoid_input.setText(str(field_result[31]))
    self.materials_to_avoid_input.setText(str(field_result[32]))
    self.hazardous_decomposition_input.setText(str(field_result[33]))
    self.toxicological_input.setPlainText(str(field_result[34]))
    self.ecological_input.setPlainText(str(field_result[35]))
    self.disposal_input.setPlainText(str(field_result[36]))
    self.transport_input.setPlainText(str(field_result[37]))
    self.regulatory_input.setPlainText(str(field_result[38]))
    self.msds_shelf_life_input.setText(str(field_result[39]))
    self.other_input.setPlainText(str(field_result[40]))
    self.btn_msds_submit.setText("Update")
    if hasattr(self, 'btn_msds_print'):
        self.btn_msds_print.setEnabled(True)
    check_empty_fields(self)  # Call validation after loading data

    # The sheet type of a saved record follows its data: no detailed hazard text = MB, otherwise DC.
    # (Only the type is set here, the saved values are never replaced by defaults.)
    is_mb = not self.hazard_preliminaries_input.text().strip()
    _sync_mode_ui(self, D.MB if is_mb else D.DC)
    if is_mb:
        self.hazard_general_note_input.clear()
        self.hazard_single_field_input.setText(str(field_result[16]))
        # section 7
        self.msds_storage_input.clear()
        self.msds_storage_single_input.setText(str(field_result[24]))
    else:
        self.hazard_single_field_input.clear()
        self.msds_storage_single_input.clear()

    # --- Section 9: Physical & Chemical Properties ---
    if hasattr(self, 'physical_properties_layout'):
        _clear_section9_rows(self)

    # [(id, msds_id, property_order, property_name, property_value), ...]
    section9_data = db_con.get_single_msds_section9(msds_id)
    if section9_data:
        for row_data in section9_data:
            row_widget = _create_property_row(self, str(row_data[3]), str(row_data[4]))
            self.physical_properties_layout.insertWidget(self.physical_properties_layout.count() - 1, row_widget)

    # --- Section 2: ingredient breakdown ---
    section2_ui.set_rows(self, [(r[3], r[4], r[5]) for r in db_con.get_single_msds_section2(msds_id)])

    _update_property_buttons(self)
    check_empty_fields(self)


def _on_msds_entry_tab(self):
    """True while the MSDS 'Data Entry' tab is the one on screen (the shortcuts only work there)."""
    return (self.main_tabs.currentWidget() is self.msds_tab
            and self.msds_sub_tabs.currentWidget() is self.msds_data_entry_tab)


def _ctrl_s(self):
    """Ctrl+S -> behave exactly like a click on Submit / Update."""
    if _on_msds_entry_tab(self) and self.btn_msds_submit.isEnabled():
        self.btn_msds_submit.click()


def _ctrl_n(self):
    """Ctrl+N -> behave exactly like a click on New Entry / Reset."""
    if _on_msds_entry_tab(self):
        reset_form(self)


def _reset_button(self):
    btn = QPushButton("↺  New Entry / Reset")
    btn.setObjectName("resetButton")
    btn.setCursor(Qt.CursorShape.PointingHandCursor)
    btn.setToolTip("Put every field back to its default value (of the selected sheet type) "
                   "and start a new entry  (Ctrl+N)")
    btn.clicked.connect(lambda: reset_form(self))
    return btn


def reset_form(self):
    """New entry: every field back to its default value (asks first)."""
    confirm = window_alert.show_message(
        self, "New Entry",
        "Reset the form to its default values and start a new entry?\nAnything not submitted yet will be lost.",
        icon_type="question", is_confirmation=True)
    if not confirm:
        return
    clear_msds_form(self)   # also drops the "editing" state, so the next Submit creates a new record
    if hasattr(self, "msds_scroll_area"):
        self.msds_scroll_area.verticalScrollBar().setValue(0)
    self.customer_name_input.setFocus()


def create_form(self):
    clear_msds_form(self)

    form_widget = QWidget()
    form_widget.setObjectName("msdsForm")
    form_widget.setStyleSheet(FORM_STYLE)
    form_widget.setMaximumWidth(FORM_MAX_W)
    main_v_layout = QVBoxLayout(form_widget)
    main_v_layout.setContentsMargins(24, 18, 24, 28)
    main_v_layout.setSpacing(18)

    # Keyboard shortcuts (window-wide, but only act while the MSDS Data Entry tab is open)
    save_shortcut = QShortcut(QKeySequence("Ctrl+S"), self)
    save_shortcut.setContext(Qt.ShortcutContext.WindowShortcut)
    save_shortcut.activated.connect(lambda: _ctrl_s(self))
    self.btn_msds_submit.setToolTip("Ctrl+S")

    new_shortcut = QShortcut(QKeySequence("Ctrl+N"), self)
    new_shortcut.setContext(Qt.ShortcutContext.WindowShortcut)
    new_shortcut.activated.connect(lambda: _ctrl_n(self))

    # === Header: title | MB-DC switch | reset ===
    header_box = QVBoxLayout()
    header_box.setSpacing(2)
    header = QLabel("Technical Data and Material Safety")
    header.setObjectName("mainHeader")
    sub = QLabel(
        "Fill in every section. Empty fields are outlined in red.&nbsp;&nbsp;"
        f'<span style="{USUAL_CHIP}">&nbsp;&nbsp;&nbsp;</span> yellow = usually changed for each product.')
    sub.setObjectName("subHeader")
    header_box.addWidget(header)
    header_box.addWidget(sub)
    header_row = QHBoxLayout()
    header_row.setSpacing(18)
    header_row.addLayout(header_box, 1)
    header_row.addLayout(_mode_toggle(self), 0)
    header_row.addWidget(_reset_button(self), 0, Qt.AlignmentFlag.AlignBottom)
    main_v_layout.addLayout(header_row)

    # ---- 1) Product Identification ----
    main_v_layout.addWidget(create_form_group("1) Product Identification", [
        ("Customer Name:", self.customer_name_input),
        ("Trade Name:", self.trade_label_input),
        ("Manufactured By:", self.manufactured_label_input),
        ("Tel No.:", self.tel_label_input),
        ("Mobile/Viber No.:", self.facsimile_label_input),
        ("Email Address:", self.email_label_input),
    ]))

    # ---- 2) Composition + ingredient breakdown ----
    main_v_layout.addWidget(section2_ui.build_group(self, _wire))

    # ---- 3) Hazard Information (MB: simplified / DC: detailed) ----
    detailed_hazard_fields = [
        ("Preliminaries:", self.hazard_preliminaries_input),
        ("Preliminary route of entry:", self.hazard_entry_route_input),
        ("Symptoms of Exposure:", self.hazard_symptoms_input),
        ("Restrictive conditions:", self.hazard_restrictive_condition_input),
        ("Eyes:", self.hazard_eyes_input),
        ("General Note:", self.hazard_general_note_input),
    ]
    self.hazard_stacked_layout.addWidget(_page(detailed_hazard_fields))  # 0  = DC
    self.hazard_stacked_layout.addWidget(_page([("", self.hazard_single_field_input)]))  # 1  = MB
    self.hazard_stacked_layout.currentChanged.connect(lambda _i, s=self.hazard_stacked_layout: _fit_stack(s))
    _fit_stack(self.hazard_stacked_layout)

    self.hazard_group_v_layout.setContentsMargins(20, 4, 20, 20)
    self.hazard_group_v_layout.setSpacing(10)
    self.hazard_group_v_layout.addLayout(self.hazard_stacked_layout)
    main_v_layout.addWidget(self.hazard_group)

    # ---- 4) 5) 6) ----
    main_v_layout.addWidget(create_form_group("4) First Aid Measures", [
        ("Inhalation:", self.first_aid_inhalation_input),
        ("Eyes:", self.first_aid_eyes),
        ("Skin:", self.first_aid_skin_input),
        ("Ingestion:", self.first_aid_ingestion_input),
    ]))
    main_v_layout.addWidget(create_form_group("5) Fire Fighting Measures",
                                              [("Details:", self.fire_fighting_media_input)]))
    main_v_layout.addWidget(create_form_group("6) Accidental Release Measures",
                                              [("Details:", self.accidental_release_input)]))

    # ---- 7) Handling and Storage (MB: storage only / DC: handling + storage) ----
    self.handling_storage_stacked_layout.addWidget(_page([
        ("Handling:", self.handling_input),
        ("Storage:", self.msds_storage_input),
    ]))  # 0  = DC
    self.handling_storage_stacked_layout.addWidget(_page([("Storage:", self.msds_storage_single_input)]))  # 1  = MB
    self.handling_storage_stacked_layout.currentChanged.connect(
        lambda _i, s=self.handling_storage_stacked_layout: _fit_stack(s))
    _fit_stack(self.handling_storage_stacked_layout)

    self.handling_storage_group_v_layout.setContentsMargins(20, 4, 20, 20)
    self.handling_storage_group_v_layout.addLayout(self.handling_storage_stacked_layout)
    main_v_layout.addWidget(self.handling_storage_group)

    # ---- 8) .. 17) ----
    main_v_layout.addWidget(create_form_group("8) Exposure Controls/Personal Protection", [
        ("Exposure Control:", self.exposure_control_input),
        ("Respiratory Protection:", self.respiratory_protection_input),
        ("Hand Protection:", self.hand_protection_input),
        ("Eye Protection:", self.eye_protection_input),
        ("Skin Protection:", self.skin_protection_input),
    ]))
    main_v_layout.addWidget(create_dynamic_section9(self))  # 9
    main_v_layout.addWidget(create_form_group("10) Stability && Reactivity", [
        ("", self.stability_reactivity_input),
        ("Conditions to avoid:", self.conditions_to_avoid_input),
        ("Materials to avoid:", self.materials_to_avoid_input),
        ("Hazardous decomposition:", self.hazardous_decomposition_input),
    ]))
    main_v_layout.addWidget(create_form_group("11) Toxicological Information", [("Details:", self.toxicological_input)]))
    main_v_layout.addWidget(create_form_group("12) Ecological Information", [("Details:", self.ecological_input)]))
    main_v_layout.addWidget(create_form_group("13) Disposal", [("Details:", self.disposal_input)]))
    main_v_layout.addWidget(create_form_group("14) Transport Information", [("Details:", self.transport_input)]))
    main_v_layout.addWidget(create_form_group("15) Regulatory Information", [("Details:", self.regulatory_input)]))
    main_v_layout.addWidget(create_form_group("16) Shelf-Life", [("Details:", self.msds_shelf_life_input)]))
    main_v_layout.addWidget(create_form_group("17) Other Information", [("Details:", self.other_input)]))

    main_v_layout.addLayout(form_btn(self))
    main_v_layout.addStretch(1)

    # centered column, never wider than FORM_MAX_W
    outer = QHBoxLayout()
    outer.setContentsMargins(0, 0, 0, 0)
    outer.addStretch(1)
    outer.addWidget(form_widget, 100)
    outer.addStretch(1)
    self.msds_form_layout.addLayout(outer)

    # Customer Name: free text + dropdown of the customers from tbl_customer
    self.customer_suggest = _CustomerSuggest(self.customer_name_input)

    # Trade Name: starts with 'Masterbatch ' / 'Colorant '; what is typed after it feeds Section 9 Appearance
    self.trade_label_input.setProperty("_trade_name", True)
    _TradeNameFocus(self.trade_label_input)
    self.trade_label_input.textChanged.connect(lambda _t: _apply_appearance(self))
    # 800 ms after typing stops in Customer or Trade Name: look for a saved sheet of the same product + customer
    self._autofill_timers = [  # keep the references, the timers are not parented
        setup_finished_typing(self, self.trade_label_input, lambda: _autofill_check(self), 800),
        setup_finished_typing(self, self.customer_name_input, lambda: _autofill_check(self), 800),
    ]

    # the widgets exist now: show the right layout, placeholders and yellow markers for the current type
    _sync_mode_ui(self, current_mode)
    _refresh_usual(self, force=True)

    # Perform initial validation after all widgets are set up
    check_empty_fields(self)


def create_dynamic_section9(self):
    """Custom dynamic layout for Section 9."""
    group = QGroupBox("9) Physical && Chemical Properties")
    group.setObjectName("section9Group")
    self.physical_properties_layout = QVBoxLayout()
    self.physical_properties_layout.setContentsMargins(20, 4, 20, 20)
    self.physical_properties_layout.setSpacing(8)
    self.physical_property_rows = []  # Reset for cleanliness

    for name, value in D.section9_defaults(current_mode):
        self.physical_properties_layout.addWidget(_create_property_row(self, name, value))

    # Add button row at the bottom
    add_row = QWidget()
    add_hlayout = QHBoxLayout(add_row)
    add_hlayout.setContentsMargins(0, 6, 0, 0)
    add_btn = QPushButton("+ Add Property")
    add_btn.setObjectName("addPropertyButton")
    add_btn.setCursor(Qt.CursorShape.PointingHandCursor)
    add_btn.clicked.connect(lambda: _add_property(self))
    add_hlayout.addWidget(add_btn)
    add_hlayout.addStretch()
    self.physical_properties_layout.addWidget(add_row)

    _update_property_buttons(self)

    group.setLayout(self.physical_properties_layout)
    return group


def _clear_section9_rows(self):
    """Remove every property row (the last item, the 'Add Property' row, stays)."""
    while self.physical_properties_layout.count() > 1:
        item = self.physical_properties_layout.takeAt(0)
        if item and item.widget():
            item.widget().deleteLater()
    self.physical_property_rows.clear()


def _set_section9_rows(self, rows):
    """Replace all property rows by `rows` = [(name, value), ...]."""
    _clear_section9_rows(self)
    for name, value in rows:
        row = _create_property_row(self, name, value)
        self.physical_properties_layout.insertWidget(self.physical_properties_layout.count() - 1, row)
    _update_property_buttons(self)


def _create_property_row(self, name, value):
    """Create a single dynamic row widget:  [name]  :  [value]  [↑] [↓] [Delete]"""
    row_widget = QWidget()
    row_layout = QHBoxLayout(row_widget)
    row_layout.setContentsMargins(0, 0, 0, 0)
    row_layout.setSpacing(8)

    name_edit = QLineEdit(name)
    name_edit.setObjectName("propertyName")
    name_edit.setMinimumWidth(180)
    value_edit = QLineEdit(value)
    value_edit.setProperty("class", "")
    colon = QLabel(":")
    colon.setObjectName("propertyColon")
    delete_btn = QPushButton("Delete")
    delete_btn.setObjectName("actionButton_delete")
    delete_btn.setFocusPolicy(Qt.FocusPolicy.NoFocus)
    up_btn = QPushButton("↑")
    up_btn.setObjectName("actionButton")
    up_btn.setFocusPolicy(Qt.FocusPolicy.NoFocus)
    down_btn = QPushButton("↓")
    down_btn.setObjectName("actionButton")
    down_btn.setFocusPolicy(Qt.FocusPolicy.NoFocus)

    row_layout.addWidget(name_edit, stretch=2)
    row_layout.addWidget(colon)
    row_layout.addWidget(value_edit, stretch=3)
    row_layout.addWidget(up_btn)
    row_layout.addWidget(down_btn)
    row_layout.addWidget(delete_btn)

    # Store references on row_widget for easy access
    row_widget.name_edit = name_edit
    row_widget.value_edit = value_edit
    row_widget.up_btn = up_btn
    row_widget.down_btn = down_btn
    row_widget.delete_btn = delete_btn

    # Track in order list
    self.physical_property_rows.append((name_edit, value_edit))

    name_edit.textChanged.connect(lambda: validate_field(name_edit))
    value_edit.textChanged.connect(lambda: validate_field(value_edit))

    # yellow bar on the value of the rows that usually change (Appearance, Light fastness, ...)
    _set_usual(value_edit, D.is_usual_section9(current_mode, name))
    name_edit.textChanged.connect(
        lambda text: _set_usual(value_edit, D.is_usual_section9(current_mode, text)))

    def delete_row():
        idx = self.physical_properties_layout.indexOf(row_widget)
        if idx != -1 and idx < self.physical_properties_layout.count() - 1:  # Not the add row
            self.physical_properties_layout.removeWidget(row_widget)
            row_widget.deleteLater()
            self.physical_property_rows.remove((name_edit, value_edit))
            _update_property_buttons(self)

    def move_up():
        idx = self.physical_properties_layout.indexOf(row_widget)
        if idx > 0 and idx < self.physical_properties_layout.count() - 1:
            self.physical_properties_layout.removeWidget(row_widget)
            self.physical_properties_layout.insertWidget(idx - 1, row_widget)
            for i, t in enumerate(self.physical_property_rows):
                if t[0] == name_edit:
                    if i > 0:
                        self.physical_property_rows[i], self.physical_property_rows[i - 1] = \
                            self.physical_property_rows[i - 1], self.physical_property_rows[i]
                    break
            _update_property_buttons(self)

    def move_down():
        idx = self.physical_properties_layout.indexOf(row_widget)
        total_rows = self.physical_properties_layout.count() - 1  # Exclude add row
        if 0 <= idx < total_rows - 1:
            self.physical_properties_layout.removeWidget(row_widget)
            self.physical_properties_layout.insertWidget(idx + 1, row_widget)
            for i, t in enumerate(self.physical_property_rows):
                if t[0] == name_edit:
                    if i < len(self.physical_property_rows) - 1:
                        self.physical_property_rows[i], self.physical_property_rows[i + 1] = \
                            self.physical_property_rows[i + 1], self.physical_property_rows[i]
                    break
            _update_property_buttons(self)

    delete_btn.clicked.connect(delete_row)
    up_btn.clicked.connect(move_up)
    down_btn.clicked.connect(move_down)

    return row_widget


def _add_property(self):
    """Add a new empty row."""
    name, ok = QInputDialog.getText(self, "Add Property", "Property Name:", text="")
    if ok and name.strip():
        row = _create_property_row(self, name.strip(), "")
        self.physical_properties_layout.insertWidget(self.physical_properties_layout.count() - 1, row)
        _update_property_buttons(self)


def _update_property_buttons(self):
    """Enable/disable up/down buttons based on position."""
    total_rows = self.physical_properties_layout.count() - 1  # Exclude add row
    for i in range(total_rows):
        item = self.physical_properties_layout.itemAt(i)
        if item and item.widget():
            row_widget = item.widget()
            if hasattr(row_widget, 'up_btn'):
                row_widget.up_btn.setEnabled(i > 0)
                row_widget.down_btn.setEnabled(i < total_rows - 1)


def _print_current_msds(self):
    """Triggers the preview/print dialog using open_msds_preview from main.py."""
    global current_msds_id
    if not current_msds_id:
        window_alert.show_message(
            self, "No Record",
            "Please save or submit the record first before printing.",
            icon_type="warning"
        )
        return

    display_text = self.trade_label_input.text().strip() or self.customer_name_input.text().strip() or "MSDS"

    if hasattr(self, 'open_msds_preview'):
        self.open_msds_preview(current_msds_id, display_text)


def _ctrl_p(self):
    """Ctrl+P -> trigger print when on the MSDS Data Entry tab."""
    on_msds_entry = (
        self.main_tabs.currentWidget() is self.msds_tab
        and self.msds_sub_tabs.currentWidget() is self.msds_data_entry_tab
    )
    if on_msds_entry:
        if hasattr(self, 'btn_msds_print') and self.btn_msds_print.isEnabled():
            self.btn_msds_print.click()
        else:
            window_alert.show_message(
                self, "Not Saved",
                "Please submit or update the MSDS record first before printing.",
                icon_type="warning"
            )
    print(self)

def form_btn(self):
    button_style = """
        QPushButton#resetButton, QPushButton#msdsSubmitButton, QPushButton#printButton {
            font-size: 14px;
            font-weight: 600;
            padding: 8px 22px;
            border-radius: 7px;
            min-height: 22px;
            max-height: 22px;
            margin: 0px;
        }

        QPushButton#resetButton {
            background-color: #ffffff;
            color: #495057;
            border: 1px solid #ced4da;
        }
        QPushButton#resetButton:hover { background-color: #f1f3f5; border: 1px solid #868e96; }
        QPushButton#resetButton:pressed { background-color: #e9ecef; }

        QPushButton#msdsSubmitButton {
            background-color: #007bff;
            color: #ffffff;
            border: none;
            min-width: 140px;
        }
        QPushButton#msdsSubmitButton:hover { background-color: #0056b3; }
        QPushButton#msdsSubmitButton:pressed { background-color: #004085; }

        QPushButton#printButton {
            background-color: #28a745;
            color: #ffffff;
            border: none;
            min-width: 130px;
        }
        QPushButton#printButton:hover { background-color: #218838; }
        QPushButton#printButton:pressed { background-color: #1e7e34; }
        QPushButton#printButton:disabled { background-color: #a3d9b1; color: #f8f9fa; }
    """

    # Ensure reset button
    reset_btn = _reset_button(self)

    # Configure Submit / Update button
    self.btn_msds_submit.setObjectName("msdsSubmitButton")
    self.btn_msds_submit.setProperty("class", "")  # Clear old class that had conflicting margin
    self.btn_msds_submit.setCursor(Qt.CursorShape.PointingHandCursor)

    # Configure Print button
    self.btn_msds_print = QPushButton("🖶  Print MSDS")
    self.btn_msds_print.setObjectName("printButton")
    self.btn_msds_print.setCursor(Qt.CursorShape.PointingHandCursor)
    self.btn_msds_print.setEnabled(False)
    self.btn_msds_print.setToolTip("Ctrl+P (Print MSDS)")
    self.btn_msds_print.clicked.connect(lambda: _print_current_msds(self))

    # Apply stylesheet to all 3
    reset_btn.setStyleSheet(button_style)
    self.btn_msds_submit.setStyleSheet(button_style)
    self.btn_msds_print.setStyleSheet(button_style)

    # Row Layout: Perfectly leveled and centered
    submit_button_row = QHBoxLayout()
    submit_button_row.setContentsMargins(0, 16, 0, 10)
    submit_button_row.setSpacing(14)
    submit_button_row.setAlignment(Qt.AlignmentFlag.AlignCenter)

    submit_button_row.addWidget(reset_btn, alignment=Qt.AlignmentFlag.AlignVCenter)
    submit_button_row.addWidget(self.btn_msds_submit, alignment=Qt.AlignmentFlag.AlignVCenter)
    submit_button_row.addWidget(self.btn_msds_print, alignment=Qt.AlignmentFlag.AlignVCenter)

    return submit_button_row


def clear_msds_form(self):
    """Reset every field to the default text of the selected sheet type (MB / DC)."""
    global current_msds_id
    try:
        current_msds_id = None  # Reset the global MSDS ID
        self._autofill_key = None  # after New Entry / Reset the same product can be auto-filled again

        if hasattr(self, 'btn_msds_print'):
            self.btn_msds_print.setEnabled(False)

        # Stop all typing timers (assuming these exist and are QTimer objects)
        if hasattr(self, 'tel_label_timer') and self.tel_label_timer.isActive():
            self.tel_label_timer.stop()
        if hasattr(self, 'facsimile_label_timer') and self.facsimile_label_timer.isActive():
            self.facsimile_label_timer.stop()
        if hasattr(self, 'email_label_timer') and self.email_label_timer.isActive():
            self.email_label_timer.stop()

        # every box -> default of the current sheet type
        for attr, text in D.defaults(current_mode).items():
            widget = getattr(self, attr, None)
            if widget is not None:
                _set_text(widget, text)

        # Reset Section 9 to the defaults of the sheet type
        if hasattr(self, 'physical_properties_layout'):
            _set_section9_rows(self, D.section9_defaults(current_mode))

        section2_ui.set_rows(self, [])

        # right layout (MB: simplified / DC: detailed), placeholders and yellow markers
        _sync_mode_ui(self, current_mode)

        # Customer: empty.  Trade Name: only the first word of the sheet type ('Masterbatch ' / 'Colorant ')
        for widget, text in (
            (self.customer_name_input, ""),
            (self.trade_label_input, D.trade_prefix_text(current_mode)),
        ):
            widget.blockSignals(True)
            widget.setText(text)
            widget.setCursorPosition(len(text))
            widget.blockSignals(False)
            # Ensure the "empty_field" class is removed if it was present
            if widget.property("class") == "empty_field":
                widget.setProperty("class", "")
                widget.style().polish(widget)

        self.btn_msds_submit.setText("Submit")
        check_empty_fields(self)  # Re-validate all fields after clearing
    except Exception as e:
        window_alert.show_message(self, "Unexpected Error", f"An error occurred: {str(e)}", icon_type="critical")


def validate_field(widget):
    """Checks if a QLineEdit or QTextEdit is empty and applies/removes the red border."""
    is_empty = False
    if isinstance(widget, QLineEdit):
        is_empty = not widget.text().strip()
        if widget.property("_trade_name") and D.trade_name_is_empty(widget.text()):
            is_empty = True          # only 'Masterbatch' / 'Colorant' typed so far
    elif isinstance(widget, QTextEdit):
        is_empty = not widget.toPlainText().strip()

    if is_empty:
        if widget.property("class") != "empty_field":
            widget.setProperty("class", "empty_field")
            widget.style().polish(widget)  # Reapply stylesheet to update appearance
    else:
        if widget.property("class") == "empty_field":
            widget.setProperty("class", "")
            widget.style().polish(widget)  # Reapply stylesheet to update appearance


def check_empty_fields(self):
    """Applies validation to all relevant input fields in the form."""
    input_fields = [
        self.customer_name_input, self.trade_label_input, self.manufactured_label_input,
        self.tel_label_input, self.facsimile_label_input, self.email_label_input,
        self.composition_input, self.hazard_preliminaries_input, self.hazard_entry_route_input,
        self.hazard_symptoms_input, self.hazard_restrictive_condition_input, self.hazard_eyes_input,
        self.hazard_general_note_input, self.first_aid_inhalation_input, self.first_aid_eyes,
        self.first_aid_skin_input, self.first_aid_ingestion_input, self.fire_fighting_media_input,
        self.accidental_release_input, self.handling_input, self.msds_storage_input,
        self.exposure_control_input, self.respiratory_protection_input, self.hand_protection_input,
        self.eye_protection_input, self.skin_protection_input, self.stability_reactivity_input,
        self.conditions_to_avoid_input, self.materials_to_avoid_input, self.hazardous_decomposition_input,
        self.toxicological_input, self.ecological_input, self.disposal_input,
        self.transport_input, self.regulatory_input, self.msds_shelf_life_input,
        self.other_input
    ]

    for field in input_fields:
        validate_field(field)

    for _, value_edit in self.physical_property_rows:
        validate_field(value_edit)