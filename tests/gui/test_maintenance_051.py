"""Regression tests for the 0.5.1 maintenance changes."""

import pytest
from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QPalette
from PySide6.QtWidgets import QApplication, QLabel, QPushButton, QTableWidget

from atica.gui.components import UnitCombo
from atica.gui.styles import LIGHT
from atica.units import default_registry, describe_unit


def settle():
    for _ in range(3):
        QApplication.processEvents()


class TestUnitEquivalence:
    @pytest.mark.parametrize(
        "symbol, expected",
        [
            ("kg", "1 kg = 1,000 g"),
            ("cm", "1 cm = 10 mm"),
            ("L", "1 L = 1,000 mL"),
            ("m", "1 m = 100 cm"),
            ("t", "1 t = 1,000 kg"),
            ("ft2", "1 ft2 = 144 in2"),
            ("dozen", "1 dozen = 12 piece"),
            ("h", "1 h = 60 min"),
            ("MPa", "10 bar"),
            ("lbf", "1 lbf ≈ 4.44822 N"),
            ("km/h", "1 km/h ≈ 0.277778 m/s"),
            ("kW", "1 kW = 1,000 W"),
            ("kWh", "1 kWh = 3.6 MJ"),
            ("Hz", "1 Hz = 60 rpm"),
            ("lbf-ft", "Nm"),
            ("kV", "1 kV = 1,000 V"),
            ("mA", "1 mA = 0.001 A"),
            ("kohm", "1 kohm = 1,000 ohm"),
            ("C", "K = °C + 273.15; °F = °C × 1.8 + 32"),
            ("F", "°C = (°F − 32) × 5/9"),
        ],
    )
    def test_text(self, symbol, expected):
        assert expected in describe_unit(symbol)

    def test_every_standard_unit_in_every_category_has_a_description(self):
        registry = default_registry()
        for category in registry.categories():
            for unit in registry.units(category):
                assert describe_unit(unit.symbol), unit.symbol

    def test_temperature_formulas_agree_with_the_library(self):
        registry = default_registry()
        for value in (-40, 0, 100):
            assert registry.convert(value, "C", "F").value == value * 1.8 + 32

    def test_custom_units(self):
        registry = default_registry().copy()
        registry.register_unit("bag", 25, "kg")
        registry.register_base_unit("sheet", "sheets")
        assert describe_unit("bag", registry=registry) == "Custom unit: 1 bag = 25 kg"
        assert describe_unit("sheet", registry=registry) == "Custom unit: no standard equivalent."

    def test_huge_custom_factors_stay_short(self):
        registry = default_registry().copy()
        registry.register_unit("huge", "1e300", "kg")
        assert describe_unit("huge", registry=registry) == "Custom unit: 1 huge ≈ 1e+300 kg"

    def test_a_custom_unit_name_is_shown_literally(self, window):
        combo = window.views["units"].convert_panel.form.widget("from_unit")
        window.state.registry.register_unit("<b>x</b>", 2, "kg")
        window.state.changed()
        combo.set_symbol("<b>x</b>")
        assert combo.hint.textFormat() == Qt.TextFormat.PlainText
        assert combo.hint.text() == "Custom unit: 1 <b>x</b> = 2 kg"

    def test_the_hint_follows_the_selection(self, window):
        form = window.views["units"].convert_panel.form
        combo = form.widget("from_unit")
        assert isinstance(combo, UnitCombo) and combo.hint.text() == "1 kg = 1,000 g"
        combo.set_symbol("cm")
        assert combo.hint.text() == "1 cm = 10 mm"
        combo.set_symbol("h")
        assert combo.hint.text() == "1 hh = 60 min"  # the converter's own time notation
        form.set_values({"category": "temperature"})  # the list is rebuilt: the hint must not go stale
        assert combo.hint.text().startswith(("°C", "K ="))


class TestSwapButton:
    def test_it_sits_between_to_and_rounding_and_swaps(self, window):
        window.navigate("units")
        settle()
        panel = window.views["units"].convert_panel
        form = panel.form
        swap = next(b for b in panel.findChildren(QPushButton) if "Swap" in b.text())

        def top(widget):
            return widget.mapTo(form, widget.rect().topLeft()).y()

        assert top(form.widget("to_unit")) < top(swap) < top(form.widget("rounding"))
        after = swap.nextInFocusChain()  # skip the hint label and containers, which never take focus
        for _ in range(20):
            if after.focusPolicy() != Qt.FocusPolicy.NoFocus:
                break
            after = after.nextInFocusChain()
        assert after is form.widget("rounding")
        swap.click()
        assert (form.values()["from_unit"], form.values()["to_unit"]) == ("g", "kg")
        assert form.widget("from_unit").hint.text() == "1 g = 1,000 mg"


class TestOperationsAndPlanning:
    def test_names(self, window):
        button = window.sidebar._buttons[4]
        assert button.accessibleName() == "Operations & Planning"
        assert button.text().strip() in ("Operations && Planning", "")
        view = window.views["production"]
        assert view.header.findChild(QLabel, "pageTitle").text() == "Operations & Planning"
        tabs = [view.tabs.tabText(i) for i in range(view.tabs.count())]
        assert tabs[:3] == ["Batches", "Time", "Capacity"]
        assert {"Machine capacity", "Manpower capacity", "Batch capacity", "Quantity constraints"} <= set(
            tabs
        )

    def test_machine_capacity(self, window):
        panel = window.views["production"].machines
        assert panel.calculate() is None  # nothing is assumed: the inputs start blank
        panel.form.set_values(
            {"machines": "4", "rate": "250", "available_time": "8", "efficiency_percent": "90"}
        )
        assert panel.calculate().headline == "7200 units"

    def test_manpower_capacity(self, window):
        panel = window.views["production"].manpower
        panel.form.set_values(
            {
                "workers": "5",
                "time_per_unit": "12",
                "available_time": "8",
                "efficiency_percent": "100",
                "non_productive_time": "1",
            }
        )
        assert panel.calculate().headline == "175 units"
        panel.form.set_values({"workers": "2.5"})
        assert panel.calculate() is None


class TestAboutText:
    def test_text_is_dark_even_under_a_dark_system_palette(self, window):
        app = QApplication.instance()
        original = app.palette()
        dark = app.palette()
        for role in (QPalette.ColorRole.WindowText, QPalette.ColorRole.Text, QPalette.ColorRole.Link):
            dark.setColor(role, QColor("#E0E0E0"))
        try:
            app.setPalette(dark)
            window.navigate("about")
            settle()
            for lab in window.views["about"].findChildren(QLabel, "aboutText"):
                lab.ensurePolished()
                assert lab.palette().color(QPalette.ColorRole.WindowText).name() == LIGHT.ink.lower()
            links = [
                lab.text() for lab in window.views["about"].findChildren(QLabel) if "<a href" in lab.text()
            ]
            assert links and all("color:%s" % LIGHT.link in text for text in links)
        finally:
            app.setPalette(original)


class TestTableHeaders:
    @pytest.mark.parametrize("size", [(1920, 1080), (1366, 768), (911, 512)])
    @pytest.mark.parametrize("screen, tab", [("materials", 0), ("materials", 1), ("packaging", 2)])
    def test_no_header_or_unit_list_is_narrower_than_its_text(self, window, size, screen, tab):
        window.resize(*size)
        window.navigate(screen, tab)
        settle()
        tables = [t for t in window.views[screen].findChildren(QTableWidget) if t.isVisible()]
        assert tables
        for table in tables:
            header = table.horizontalHeader()
            for col in range(table.columnCount()):
                assert table.columnWidth(col) >= header.sectionSizeHint(col)
                for row in range(table.rowCount()):
                    widget = table.cellWidget(row, col)
                    assert widget is None or table.columnWidth(col) >= widget.sizeHint().width()
