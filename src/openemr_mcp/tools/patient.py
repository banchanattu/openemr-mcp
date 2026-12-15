"""Patient search tool."""

import re
from datetime import date
from uuid import UUID

from openemr_mcp.data_source import get_effective_data_source, get_http_client
from openemr_mcp.repositories._errors import ToolError
from openemr_mcp.schemas import PatientCreate, PatientMatch

MOCK_PATIENTS: list[PatientMatch] = [
    PatientMatch(patient_id="p001", full_name="John Doe", dob="1985-02-10", sex="Male", city="Anytown"),
    PatientMatch(patient_id="p002", full_name="Jane Smith", dob="1990-07-22", sex="Female", city="Springfield"),
    PatientMatch(patient_id="p003", full_name="Asha Patel", dob="1978-11-03", sex="Female", city="Portland"),
    PatientMatch(patient_id="p004", full_name="Carlos Rivera", dob="1972-04-15", sex="Male", city="Miami"),
    PatientMatch(patient_id="p005", full_name="Maria Garcia", dob="1988-09-30", sex="Female", city="Houston"),
    PatientMatch(patient_id="p006", full_name="David Chen", dob="1965-12-08", sex="Male", city="San Francisco"),
    PatientMatch(patient_id="p007", full_name="Fatima Al-Hassan", dob="1995-01-20", sex="Female", city="Dearborn"),
    PatientMatch(patient_id="p008", full_name="Robert Williams", dob="1950-06-14", sex="Male", city="Chicago"),
    PatientMatch(patient_id="p009", full_name="Priya Sharma", dob="1983-03-25", sex="Female", city="Edison"),
    PatientMatch(patient_id="p010", full_name="James Wilson", dob="1970-11-11", sex="Male", city="Denver"),
    PatientMatch(patient_id="p011", full_name="Yuki Tanaka", dob="1992-07-04", sex="Female", city="Seattle"),
    PatientMatch(patient_id="p012", full_name="Michael Brown", dob="1958-08-19", sex="Male", city="Phoenix"),
    PatientMatch(patient_id="p013", full_name="Linda Martinez", dob="1975-05-02", sex="Female", city="Dallas"),
    PatientMatch(patient_id="p014", full_name="Ahmed Omar", dob="1980-10-28", sex="Male", city="Minneapolis"),
    PatientMatch(patient_id="p015", full_name="Sarah O'Brien", dob="1999-02-14", sex="Female", city="Boston"),
    PatientMatch(patient_id="p016", full_name="Wei Zhang", dob="1968-01-07", sex="Male", city="New York"),
    PatientMatch(patient_id="p017", full_name="Emily Davis", dob="1993-06-18", sex="Female", city="Austin"),
    PatientMatch(patient_id="p018", full_name="Oluwaseun Adeyemi", dob="1987-12-22", sex="Male", city="Atlanta"),
    PatientMatch(patient_id="p019", full_name="Rosa Hernandez", dob="1961-09-05", sex="Female", city="Los Angeles"),
    PatientMatch(patient_id="p020", full_name="Nikolai Petrov", dob="1977-04-30", sex="Male", city="Anchorage"),
    PatientMatch(patient_id="p021", full_name="Grace Kim", dob="2001-08-12", sex="Female", city="Baltimore"),
    PatientMatch(patient_id="p022", full_name="Thomas Anderson", dob="1955-03-17", sex="Male", city="Detroit"),
    PatientMatch(patient_id="p023", full_name="Aisha Mohammed", dob="1990-11-29", sex="Female", city="Columbus"),
    PatientMatch(patient_id="p024", full_name="John Yoohoo", dob="1991-05-16", sex="Male", city="Reno"),
]

_VALID_BIRTH_SEX = {
    "male": "Male",
    "female": "Female",
    "other": "Other",
    "unknown": "Unknown",
}
DEFAULT_PATIENT_LIST_LIMIT = 50


def _normalize_name_part(value: str, field_name: str) -> str:
    cleaned = (value or "").strip()
    if not cleaned:
        raise ToolError(f"{field_name} is required.")
    return cleaned


def _normalize_date_of_birth(value: str) -> str:
    cleaned = (value or "").strip()
    if not cleaned:
        raise ToolError("date_of_birth is required.")
    try:
        date.fromisoformat(cleaned)
    except ValueError as exc:
        raise ToolError("date_of_birth must be in YYYY-MM-DD format.") from exc
    return cleaned


def _normalize_birth_sex(value: str) -> str:
    cleaned = (value or "").strip().lower()
    if not cleaned:
        raise ToolError("birth_sex is required.")
    normalized = _VALID_BIRTH_SEX.get(cleaned)
    if normalized is None:
        raise ToolError("birth_sex must be one of: Male, Female, Other, Unknown.")
    return normalized


def _next_mock_patient_id() -> str:
    max_pid = 0
    for patient in MOCK_PATIENTS:
        raw = patient.patient_id.lstrip("pP")
        try:
            max_pid = max(max_pid, int(raw))
        except ValueError:
            continue
    return f"p{max_pid + 1:03d}"


def _normalize_patient_list_limit(limit: int | None) -> int:
    if limit is None:
        return DEFAULT_PATIENT_LIST_LIMIT
    try:
        normalized = int(limit)
    except (TypeError, ValueError) as exc:
        raise ToolError("limit must be an integer.") from exc
    if normalized <= 0:
        raise ToolError("limit must be greater than 0.")
    return normalized


def run_patient_list(limit: int = DEFAULT_PATIENT_LIST_LIMIT) -> list[PatientMatch]:
    normalized_limit = _normalize_patient_list_limit(limit)
    ds = get_effective_data_source()
    if ds == "api":
        from openemr_mcp.repositories.fhir_api import list_patients_api

        return list_patients_api(normalized_limit, get_http_client())
    return list(MOCK_PATIENTS[:normalized_limit])


def run_patient_search(query: str) -> list[PatientMatch]:
    q = (query or "").strip()
    if not q:
        raise ToolError("query is required for patient search. Use patient_list to list patients.")
    ds = get_effective_data_source()
    if ds == "api":
        from openemr_mcp.repositories.fhir_api import search_patients_api

        return search_patients_api(q, get_http_client())
    q_lower = q.lower()
    return [p for p in MOCK_PATIENTS if q_lower in p.full_name.lower()]


def run_patient_lookup(query: str) -> dict:
    """Return an explicit successful search result, including when no patients match."""
    if get_effective_data_source() != "api":
        raise ToolError("Patient lookup requires the OpenEMR API data source.")
    patients = run_patient_search(query)
    return {
        "searchSucceeded": True,
        "patients": [
            {
                "patient_id": patient.patient_id,
                "full_name": patient.full_name,
                "dob": patient.dob or "",
            }
            for patient in patients
        ],
    }


def run_get_patient_by_id(pid: int) -> PatientMatch | None:
    if pid <= 0:
        return None
    ds = get_effective_data_source()
    if ds == "api":
        from openemr_mcp.repositories.fhir_api import get_patient_by_pid_api

        return get_patient_by_pid_api(pid, get_http_client())
    pid_str_padded = f"p{pid:03d}"
    pid_str_plain = f"p{pid}"
    for p in MOCK_PATIENTS:
        if p.patient_id in (pid_str_padded, pid_str_plain):
            return p
    return None


def run_patient_contact(patient_id: str) -> dict[str, str]:
    if get_effective_data_source() != "api":
        raise ToolError("Patient contact lookup requires the OpenEMR API data source.")
    from openemr_mcp.repositories.fhir_api import get_patient_contact_api

    return get_patient_contact_api(patient_id, get_http_client())


def run_update_patient_contact(
    patient_id: str,
    address: str | None = None,
    zip: str | None = None,
    phone: str | None = None,
    fill_only: bool = False,
) -> dict[str, str]:
    """Update only the supplied contact fields on an existing OpenEMR patient."""
    if get_effective_data_source() != "api":
        raise ToolError("Patient contact updates require the OpenEMR API data source.")
    try:
        patient_uuid = str(UUID(patient_id.removeprefix("p")))
    except (ValueError, AttributeError) as exc:
        raise ToolError("A valid OpenEMR patient UUID is required.") from exc

    updates = {}
    for field, column, value, pattern in (
        ("address", "street", address, r"[^\r\n]{1,255}"),
        ("zip", "postal_code", zip, r"[0-9]{5}(?:-[0-9]{4})?"),
        ("phone", "phone_home", phone, r"[+0-9(). -]{7,30}"),
    ):
        if value is None:
            continue
        if not isinstance(value, str) or not re.fullmatch(pattern, value.strip()):
            raise ToolError(f"Invalid patient {field}.")
        if field == "phone" and len(re.sub(r"[^0-9]", "", value)) not in (10, 11):
            raise ToolError("Invalid patient phone.")
        updates[column] = value.strip()
    if not updates:
        raise ToolError("Supply at least one contact field to update.")

    http_client = get_http_client()
    path = f"patient/{patient_uuid}"
    if fill_only:
        current = http_client.get_rest(path)
        record = current.get("data") if isinstance(current, dict) else None
        if (
            not isinstance(record, dict)
            or current.get("validationErrors") != []
            or current.get("internalErrors") != []
            or record.get("uuid") != patient_uuid
            or any(column not in record or str(record[column] or "").strip()
                   for column in ("street", "postal_code", "phone_home", "phone_cell", "phone_biz"))
        ):
            raise ToolError("The patient's contact details could not be confirmed blank.")
    result = http_client.put_rest(path, updates)
    data = result.get("data") if isinstance(result, dict) else None
    if (
        not isinstance(result, dict)
        or result.get("validationErrors") != []
        or result.get("internalErrors") != []
        or not isinstance(data, dict)
        or data.get("uuid") != patient_uuid
        or any(str(data.get(column) or "") != value for column, value in updates.items())
    ):
        raise ToolError("OpenEMR did not confirm the requested contact update.")
    return {
        "patient_id": patient_id,
        "address": updates.get("street", ""),
        "zip": updates.get("postal_code", ""),
        "phone": updates.get("phone_home", ""),
    }


def run_create_patient(
    first_name: str,
    last_name: str,
    date_of_birth: str,
    birth_sex: str,
    address: str | None = None,
    zip: str | None = None,
) -> PatientMatch:
    payload = PatientCreate(
        first_name=_normalize_name_part(first_name, "first_name"),
        last_name=_normalize_name_part(last_name, "last_name"),
        date_of_birth=_normalize_date_of_birth(date_of_birth),
        birth_sex=_normalize_birth_sex(birth_sex),
        address=address.strip() if address is not None else None,
        zip=zip.strip() if zip is not None else None,
    )
    ds = get_effective_data_source()
    if ds == "api":
        from openemr_mcp.repositories.fhir_api import create_patient_api

        return create_patient_api(payload, get_http_client())
    patient = PatientMatch(
        patient_id=_next_mock_patient_id(),
        full_name=f"{payload.first_name} {payload.last_name}",
        dob=payload.date_of_birth,
        sex=payload.birth_sex,
        city=None,
    )
    MOCK_PATIENTS.append(patient)
    return patient
