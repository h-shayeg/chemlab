"""test types taxonomy and seed

Revision ID: 0004
Revises: 0003
Create Date: 2026-12-15
"""

from collections.abc import Sequence
from typing import Any

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0004"
down_revision: str | None = "0003"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_NUM: dict[str, Any] = {"type": "number"}
_INT: dict[str, Any] = {"type": "integer", "minimum": 1}
_STR: dict[str, Any] = {"type": "string"}
_STR_ARR: dict[str, Any] = {"type": "array", "items": {"type": "string"}}


def _enum(*values: str) -> dict[str, Any]:
    return {"type": "string", "enum": list(values)}


def _schema(
    properties: dict[str, dict[str, Any]],
    chart: tuple[str, str] | None = None,
) -> dict[str, Any]:
    schema: dict[str, Any] = {
        "type": "object",
        "additionalProperties": True,
        "properties": properties,
    }
    if chart is not None:
        schema["x-chart"] = {"x": chart[0], "y": chart[1]}
    return schema


_THERMAL_PROPS: dict[str, dict[str, Any]] = {
    "temp_start_c": _NUM,
    "temp_end_c": _NUM,
    "heating_rate_c_min": _NUM,
    "atmosphere": _enum("N2", "Air", "Ar", "O2"),
}


def _seed_rows() -> list[dict[str, Any]]:
    specs: list[tuple[str, str, str, str, dict[str, Any]]] = [
        (
            "FTIR",
            "spectroscopy",
            "Fourier-transform infrared spectroscopy",
            "طیف‌سنجی فروسرخ تبدیل فوریه",
            _schema(
                {
                    "range_start_cm1": _NUM,
                    "range_end_cm1": _NUM,
                    "resolution_cm1": _NUM,
                    "scans": _INT,
                    "mode": _enum("ATR", "KBr", "transmission"),
                },
                ("Wavenumber (cm⁻¹)", "Transmittance (%)"),
            ),
        ),
        (
            "UV_VIS",
            "spectroscopy",
            "UV-Vis spectroscopy",
            "طیف‌سنجی فرابنفش-مرئی",
            _schema(
                {
                    "wavelength_start_nm": _NUM,
                    "wavelength_end_nm": _NUM,
                    "solvent": _STR,
                    "path_length_mm": _NUM,
                },
                ("Wavelength (nm)", "Absorbance (a.u.)"),
            ),
        ),
        (
            "RAMAN",
            "spectroscopy",
            "Raman spectroscopy",
            "طیف‌سنجی رامان",
            _schema(
                {
                    "laser_nm": _NUM,
                    "power_mw": _NUM,
                    "range_start_cm1": _NUM,
                    "range_end_cm1": _NUM,
                },
                ("Raman shift (cm⁻¹)", "Intensity (a.u.)"),
            ),
        ),
        (
            "NMR",
            "spectroscopy",
            "Nuclear magnetic resonance",
            "طیف‌سنجی رزونانس مغناطیسی هسته",
            _schema(
                {
                    "nucleus": _enum("1H", "13C", "19F", "31P", "29Si"),
                    "frequency_mhz": _NUM,
                    "solvent": _STR,
                },
                ("Chemical shift (ppm)", "Intensity (a.u.)"),
            ),
        ),
        (
            "XPS",
            "spectroscopy",
            "X-ray photoelectron spectroscopy",
            "طیف‌سنجی فوتوالکترون پرتو ایکس",
            _schema(
                {
                    "source": _enum("Al Kα", "Mg Kα"),
                    "pass_energy_ev": _NUM,
                    "region": _STR,
                },
                ("Binding energy (eV)", "Intensity (counts)"),
            ),
        ),
        (
            "PL",
            "spectroscopy",
            "Photoluminescence spectroscopy",
            "طیف‌سنجی فوتولومینسانس",
            _schema(
                {
                    "excitation_nm": _NUM,
                    "emission_start_nm": _NUM,
                    "emission_end_nm": _NUM,
                },
                ("Wavelength (nm)", "Intensity (a.u.)"),
            ),
        ),
        (
            "EDS",
            "spectroscopy",
            "Energy-dispersive X-ray spectroscopy",
            "طیف‌سنجی پراکندگی انرژی پرتو ایکس",
            _schema(
                {
                    "accelerating_voltage_kv": _NUM,
                    "elements": _STR_ARR,
                },
                ("Energy (keV)", "Counts"),
            ),
        ),
        (
            "SEM",
            "microscopy",
            "Scanning electron microscopy",
            "میکروسکوپ الکترونی روبشی",
            _schema(
                {
                    "accelerating_voltage_kv": _NUM,
                    "magnification": _NUM,
                    "coating": _STR,
                },
            ),
        ),
        (
            "TEM",
            "microscopy",
            "Transmission electron microscopy",
            "میکروسکوپ الکترونی عبوری",
            _schema(
                {
                    "accelerating_voltage_kv": _NUM,
                    "magnification": _NUM,
                    "mode": _enum("TEM", "HRTEM", "SAED", "STEM"),
                },
            ),
        ),
        (
            "AFM",
            "microscopy",
            "Atomic force microscopy",
            "میکروسکوپ نیروی اتمی",
            _schema(
                {
                    "mode": _enum("contact", "tapping", "non-contact"),
                    "scan_size_um": _NUM,
                },
            ),
        ),
        (
            "XRD",
            "structural",
            "X-ray diffraction",
            "پراش پرتو ایکس",
            _schema(
                {
                    "two_theta_start": _NUM,
                    "two_theta_end": _NUM,
                    "step": _NUM,
                    "radiation": _enum("Cu Kα", "Co Kα", "Mo Kα"),
                },
                ("2θ (°)", "Intensity (a.u.)"),
            ),
        ),
        (
            "BET",
            "structural",
            "BET surface area",
            "سطح ویژه به روش BET",
            _schema(
                {
                    "adsorbate": _enum("N2", "Ar", "CO2"),
                    "degas_temp_c": _NUM,
                    "degas_time_h": _NUM,
                },
                ("Relative pressure (P/P₀)", "Quantity adsorbed (cm³/g STP)"),
            ),
        ),
        (
            "DLS",
            "structural",
            "Dynamic light scattering",
            "پراکندگی نور دینامیکی",
            _schema(
                {
                    "dispersant": _STR,
                    "temperature_c": _NUM,
                },
                ("Size (nm)", "Intensity (%)"),
            ),
        ),
        (
            "ZETA",
            "structural",
            "Zeta potential",
            "پتانسیل زتا",
            _schema(
                {
                    "dispersant": _STR,
                    "ph": _NUM,
                    "temperature_c": _NUM,
                },
            ),
        ),
        (
            "TGA",
            "thermal",
            "Thermogravimetric analysis",
            "آنالیز وزن‌سنجی حرارتی",
            _schema(
                dict(_THERMAL_PROPS),
                ("Temperature (°C)", "Weight (%)"),
            ),
        ),
        (
            "DSC",
            "thermal",
            "Differential scanning calorimetry",
            "گرماسنجی روبشی تفاضلی",
            _schema(
                dict(_THERMAL_PROPS),
                ("Temperature (°C)", "Heat flow (mW)"),
            ),
        ),
        (
            "DTA",
            "thermal",
            "Differential thermal analysis",
            "آنالیز حرارتی تفاضلی",
            _schema(
                dict(_THERMAL_PROPS),
                ("Temperature (°C)", "ΔT (°C)"),
            ),
        ),
        (
            "CV",
            "electrochemistry",
            "Cyclic voltammetry",
            "ولتامتری چرخه‌ای",
            _schema(
                {
                    "scan_rate_mv_s": _NUM,
                    "potential_start_v": _NUM,
                    "potential_end_v": _NUM,
                    "cycles": _INT,
                    "electrolyte": _STR,
                    "reference_electrode": _STR,
                },
                ("Potential (V)", "Current (mA)"),
            ),
        ),
        (
            "EIS",
            "electrochemistry",
            "Electrochemical impedance spectroscopy",
            "طیف‌سنجی امپدانس الکتروشیمیایی",
            _schema(
                {
                    "freq_start_hz": _NUM,
                    "freq_end_hz": _NUM,
                    "amplitude_mv": _NUM,
                    "electrolyte": _STR,
                },
                ("Z′ (Ω)", "−Z″ (Ω)"),
            ),
        ),
        (
            "GCD",
            "electrochemistry",
            "Galvanostatic charge-discharge",
            "شارژ و دشارژ گالوانواستاتیک",
            _schema(
                {
                    "current_density_a_g": _NUM,
                    "potential_min_v": _NUM,
                    "potential_max_v": _NUM,
                    "cycles": _INT,
                    "electrolyte": _STR,
                },
                ("Time (s)", "Potential (V)"),
            ),
        ),
        (
            "LSV",
            "electrochemistry",
            "Linear sweep voltammetry",
            "ولتامتری روبش خطی",
            _schema(
                {
                    "scan_rate_mv_s": _NUM,
                    "potential_start_v": _NUM,
                    "potential_end_v": _NUM,
                    "electrolyte": _STR,
                    "reference_electrode": _STR,
                },
                ("Potential (V)", "Current density (mA/cm²)"),
            ),
        ),
    ]
    return [
        {
            "code": code,
            "category": category,
            "name_en": name_en,
            "name_fa": name_fa,
            "metadata_schema": metadata_schema,
            "schema_version": 1,
            "sort_order": (idx + 1) * 10,
            "is_active": True,
        }
        for idx, (code, category, name_en, name_fa, metadata_schema) in enumerate(specs)
    ]


def upgrade() -> None:
    test_types = op.create_table(
        "test_types",
        sa.Column("code", sa.Text(), nullable=False),
        sa.Column("category", sa.Text(), nullable=False),
        sa.Column("name_en", sa.Text(), nullable=False),
        sa.Column("name_fa", sa.Text(), nullable=False),
        sa.Column("metadata_schema", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column(
            "schema_version",
            sa.SmallInteger(),
            nullable=False,
            server_default=sa.text("1"),
        ),
        sa.Column(
            "sort_order",
            sa.Integer(),
            nullable=False,
            server_default=sa.text("0"),
        ),
        sa.Column(
            "is_active",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("true"),
        ),
        sa.PrimaryKeyConstraint("code", name="pk_test_types"),
        sa.CheckConstraint(
            "category IN ('spectroscopy','microscopy','structural','thermal','electrochemistry')",
            name="ck_test_types_category",
        ),
    )
    op.bulk_insert(test_types, _seed_rows())


def downgrade() -> None:
    op.drop_table("test_types")
