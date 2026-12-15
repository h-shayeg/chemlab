"""Add Persian field titles to seeded test type metadata schemas."""

import json
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0006"
down_revision: str | Sequence[str] | None = "0005"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

TITLES: dict[str, str] = {
    "range_start_cm1": "شروع بازه (cm⁻¹)",
    "range_end_cm1": "پایان بازه (cm⁻¹)",
    "resolution_cm1": "تفکیک‌پذیری (cm⁻¹)",
    "scans": "تعداد اسکن",
    "mode": "حالت",
    "wavelength_start_nm": "طول موج شروع (nm)",
    "wavelength_end_nm": "طول موج پایان (nm)",
    "solvent": "حلال",
    "path_length_mm": "طول مسیر نوری (mm)",
    "laser_nm": "طول موج لیزر (nm)",
    "power_mw": "توان لیزر (mW)",
    "nucleus": "هسته",
    "frequency_mhz": "فرکانس (MHz)",
    "source": "منبع پرتو",
    "pass_energy_ev": "انرژی عبور (eV)",
    "region": "ناحیهٔ طیف",
    "excitation_nm": "طول موج برانگیختگی (nm)",
    "emission_start_nm": "شروع نشر (nm)",
    "emission_end_nm": "پایان نشر (nm)",
    "accelerating_voltage_kv": "ولتاژ شتاب‌دهنده (kV)",
    "elements": "عنصرها",
    "magnification": "بزرگنمایی",
    "coating": "پوشش",
    "scan_size_um": "اندازهٔ اسکن (µm)",
    "two_theta_start": "شروع 2θ (°)",
    "two_theta_end": "پایان 2θ (°)",
    "step": "گام (°)",
    "radiation": "پرتو",
    "adsorbate": "گاز جذب‌شونده",
    "degas_temp_c": "دمای گاززدایی (°C)",
    "degas_time_h": "زمان گاززدایی (h)",
    "dispersant": "محیط پخش",
    "temperature_c": "دما (°C)",
    "ph": "pH",
    "temp_start_c": "دمای شروع (°C)",
    "temp_end_c": "دمای پایان (°C)",
    "heating_rate_c_min": "سرعت گرمایش (°C/min)",
    "atmosphere": "اتمسفر",
    "scan_rate_mv_s": "سرعت روبش (mV/s)",
    "potential_start_v": "پتانسیل شروع (V)",
    "potential_end_v": "پتانسیل پایان (V)",
    "cycles": "تعداد چرخه",
    "electrolyte": "الکترولیت",
    "reference_electrode": "الکترود مرجع",
    "freq_start_hz": "فرکانس شروع (Hz)",
    "freq_end_hz": "فرکانس پایان (Hz)",
    "amplitude_mv": "دامنه (mV)",
    "current_density_a_g": "چگالی جریان (A/g)",
    "potential_min_v": "کمینهٔ پتانسیل (V)",
    "potential_max_v": "بیشینهٔ پتانسیل (V)",
}


def _load_schema(raw: object) -> dict[str, object] | None:
    parsed = json.loads(raw) if isinstance(raw, str) else raw
    if not isinstance(parsed, dict):
        return None
    return dict(parsed)


def upgrade() -> None:
    conn = op.get_bind()
    rows = conn.execute(sa.text("SELECT code, metadata_schema FROM test_types")).fetchall()
    for code, raw_schema in rows:
        schema = _load_schema(raw_schema)
        if schema is None:
            continue
        props = schema.get("properties")
        if not isinstance(props, dict):
            continue
        changed = False
        updated_props: dict[str, object] = {}
        for key, prop in props.items():
            if isinstance(prop, dict) and key in TITLES:
                updated_prop = dict(prop)
                updated_prop["title"] = TITLES[key]
                updated_props[key] = updated_prop
                changed = True
            else:
                updated_props[key] = prop
        if changed:
            schema["properties"] = updated_props
            conn.execute(
                sa.text(
                    "UPDATE test_types SET metadata_schema = CAST(:schema AS jsonb) "
                    "WHERE code = :code"
                ),
                {"code": code, "schema": json.dumps(schema, ensure_ascii=False)},
            )


def downgrade() -> None:
    conn = op.get_bind()
    rows = conn.execute(sa.text("SELECT code, metadata_schema FROM test_types")).fetchall()
    for code, raw_schema in rows:
        schema = _load_schema(raw_schema)
        if schema is None:
            continue
        props = schema.get("properties")
        if not isinstance(props, dict):
            continue
        changed = False
        updated_props: dict[str, object] = {}
        for key, prop in props.items():
            if isinstance(prop, dict) and "title" in prop:
                updated_prop = dict(prop)
                updated_prop.pop("title", None)
                updated_props[key] = updated_prop
                changed = True
            else:
                updated_props[key] = prop
        if changed:
            schema["properties"] = updated_props
            conn.execute(
                sa.text(
                    "UPDATE test_types SET metadata_schema = CAST(:schema AS jsonb) "
                    "WHERE code = :code"
                ),
                {"code": code, "schema": json.dumps(schema, ensure_ascii=False)},
            )
