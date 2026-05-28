from __future__ import annotations

import os
import re
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd


DATA_DIR = Path(os.environ.get("AKERON_DATA_DIR", Path.home() / "Desktop")).expanduser()


CSV_FILES = {
    "project_time": "ProjectTime.csv",
    "resource_hours": "HResourceHours.csv",
    "future_planner": "HRFuturePlanner.csv",
    "appointment": "HRAppointment.csv",
    "absence": "HRAbsence.csv",
    "phase": "ProjectPhaseHR.csv",
    "project": "Project.csv",
    "milestone": "ProjectMilestone.csv",
    "sale": "ProjectSale.csv",
    "passive": "ProjectPassiveInstalment.csv",
    "overheads": "ProjectOverheadsCost.csv",
    "other_cost": "ProjectOtherCost.csv",
    "resource": "HResource.csv",
    "internal_user": "InternalUser.csv",
    "customer": "Customer.csv",
    "role": "HRRole.csv",
    "business_unit": "BusinessUnit.csv",
    "calendar": "Calendar.csv",
}


def parse_number(value: Any) -> float:
    if value is None:
        return 0.0
    text = str(value).strip()
    if not text:
        return 0.0
    if "," in text:
        text = text.replace(".", "").replace(",", ".")
    elif re.fullmatch(r"-?\d{1,3}(\.\d{3})+", text):
        text = text.replace(".", "")
    try:
        return float(text)
    except ValueError:
        return 0.0


def parse_date(value: Any) -> pd.Timestamp:
    text = str(value or "").strip()
    if not text:
        return pd.NaT
    return pd.to_datetime(text[:10], errors="coerce")


def iso(value: Any) -> str | None:
    value = parse_date(value)
    if pd.isna(value):
        return None
    return value.date().isoformat()


def today() -> pd.Timestamp:
    return pd.Timestamp(date.today())


def month_key(series: pd.Series) -> pd.Series:
    return pd.to_datetime(series, errors="coerce").dt.to_period("M").astype(str)


def read_clean_csv(filename: str, expected_cols: int | None = None) -> pd.DataFrame:
    path = DATA_DIR / filename
    if not path.exists():
        return pd.DataFrame()
    with path.open(encoding="utf-8-sig", errors="replace") as handle:
        header = handle.readline().rstrip("\n\r").split(";")
        rows: list[list[str]] = []
        for line in handle:
            parts = line.rstrip("\n\r").split(";")
            if expected_cols and len(parts) != expected_cols:
                continue
            if len(parts) == len(header):
                rows.append(parts)
    return pd.DataFrame(rows, columns=header)


def read_fixed_prefix_csv(filename: str, prefix_cols: int, record_prefix: str | None = None) -> pd.DataFrame:
    path = DATA_DIR / filename
    if not path.exists():
        return pd.DataFrame()
    with path.open(encoding="utf-8-sig", errors="replace") as handle:
        header = handle.readline().rstrip("\n\r").split(";")
        columns = header[:prefix_cols]
        rows: list[list[str]] = []
        for line in handle:
            parts = line.rstrip("\n\r").split(";")
            if len(parts) < prefix_cols:
                continue
            if record_prefix and not parts[0].startswith(record_prefix):
                continue
            rows.append(parts[:prefix_cols])
    return pd.DataFrame(rows, columns=columns)


def numeric_columns(df: pd.DataFrame, columns: list[str]) -> pd.DataFrame:
    for col in columns:
        if col in df.columns:
            text = df[col].fillna("").astype(str).str.strip()
            has_comma = text.str.contains(",", regex=False)
            normalized = text.copy()
            normalized.loc[has_comma] = normalized.loc[has_comma].str.replace(".", "", regex=False).str.replace(",", ".", regex=False)
            normalized.loc[~has_comma] = normalized.loc[~has_comma].str.replace(r"(?<=\d)\.(?=\d{3}(?:\D|$))", "", regex=True)
            df[col] = pd.to_numeric(normalized, errors="coerce").fillna(0)
    return df


def date_columns(df: pd.DataFrame, columns: list[str]) -> pd.DataFrame:
    for col in columns:
        if col in df.columns:
            df[col] = pd.to_datetime(df[col].fillna("").astype(str).str.strip().str.slice(0, 10), errors="coerce")
    return df


@dataclass
class Dataset:
    tables: dict[str, pd.DataFrame]
    loaded_at: datetime
    data_dir: Path

    def table(self, name: str) -> pd.DataFrame:
        return self.tables.get(name, pd.DataFrame()).copy()


def load_dataset() -> Dataset:
    tables: dict[str, pd.DataFrame] = {}
    tables["project_time"] = read_fixed_prefix_csv(CSV_FILES["project_time"], 38, "BWT_")
    tables["appointment"] = read_fixed_prefix_csv(CSV_FILES["appointment"], 14)

    clean_specs = {
        "resource_hours": 11,
        "future_planner": 10,
        "absence": 15,
        "phase": 22,
        "project": 28,
        "milestone": 58,
        "sale": 22,
        "passive": 12,
        "overheads": 23,
        "other_cost": 10,
        "resource": 61,
        "internal_user": 6,
        "customer": 22,
        "role": 7,
        "business_unit": 7,
        "calendar": 10,
    }
    for key, expected in clean_specs.items():
        tables[key] = read_clean_csv(CSV_FILES[key], expected)

    prepare_tables(tables)
    return Dataset(tables=tables, loaded_at=datetime.now(), data_dir=DATA_DIR)


def prepare_tables(tables: dict[str, pd.DataFrame]) -> None:
    pt = tables["project_time"]
    if not pt.empty:
        numeric_columns(
            pt,
            [
                "WorkHours",
                "AmountCostWorkHours",
                "BilledWorkHours",
                "CostBilledWorkHours",
                "TravelHours",
                "AmountCosTravelHours",
                "BilledTravelHours",
                "CostBilledTravelHours",
            ],
        )
        date_columns(pt, ["ProjectTimeDate"])
        pt["ActualHours"] = pt.get("WorkHours", 0) + pt.get("TravelHours", 0)
        pt["ActualCost"] = pt.get("AmountCostWorkHours", 0) + pt.get("AmountCosTravelHours", 0)
        pt["Month"] = month_key(pt["ProjectTimeDate"])

    rh = tables["resource_hours"]
    if not rh.empty:
        numeric_columns(
            rh,
            [
                "WorkableHours",
                "WorkedHours",
                "CustomerProjectHours",
                "TotalAbsenceHours",
                "VacationLeaveHours",
                "OtherAbsencesHours",
            ],
        )
        date_columns(rh, ["HoursReferenceDate"])
        rh["Month"] = month_key(rh["HoursReferenceDate"])

    fp = tables["future_planner"]
    if not fp.empty:
        numeric_columns(
            fp,
            ["WorkableHours", "ConfirmedHours", "ToBeConfirmedHours", "AbsenceHours", "RecordedHours", "ScheduledHours"],
        )
        date_columns(fp, ["FutureDate"])
        fp["AvailableHours"] = fp["WorkableHours"] - fp["AbsenceHours"]
        fp["CommittedHours"] = fp["ConfirmedHours"] + fp["ToBeConfirmedHours"] + fp["ScheduledHours"]
        fp["FreeHours"] = fp["AvailableHours"] - fp["CommittedHours"]
        fp["Month"] = month_key(fp["FutureDate"])

    phase = tables["phase"]
    if not phase.empty:
        numeric_columns(phase, ["ExpectedHours", "ExpectedCostAmount", "ExpectedHoursQuot", "ExpectedCostHoursQuot"])
        date_columns(phase, ["ExpectedStartDate", "ExpectedEndDate", "EffectiveStartDate", "EffectiveEndDate"])

    app = tables["appointment"]
    if not app.empty:
        numeric_columns(app, ["InterventionHours"])
        date_columns(app, ["InterventionDate"])
        app = app[(app["InterventionDate"] >= pd.Timestamp("2023-01-01")) & (app["InterventionDate"] <= pd.Timestamp("2030-12-31"))].copy()
        tables["appointment"] = app
        app["Month"] = month_key(app["InterventionDate"])

    absence = tables["absence"]
    if not absence.empty:
        numeric_columns(absence, ["AbsenceHours"])
        date_columns(absence, ["AbsenceDate", "ApproveDate"])
        absence["Month"] = month_key(absence["AbsenceDate"])

    for key, col_date, nums in [
        ("sale", "DocumentDate", ["Quantity", "NetAmount"]),
        ("passive", "InstalmentDate", ["Quantity", "Amount"]),
        ("overheads", "CreationDate", ["AmountCost", "TotalAmountExpected", "TotalAmountEffective"]),
        ("other_cost", "DateCost", ["ExpectedOtherCost", "EffectiveOtherCost"]),
        ("project", "ProjectDate", []),
        ("milestone", "ExpectedStartDate", [
            "MilestoneValue",
            "ExpectedHours",
            "ExpectedLaborCost",
            "HoursWorked",
            "LaborCost",
            "InstallBilledValue",
            "Purchases",
            "ReimbursmentValue",
        ]),
    ]:
        df = tables[key]
        if not df.empty:
            numeric_columns(df, nums)
            date_columns(df, [col_date])
            if key == "project":
                date_columns(df, ["OpenDate", "CloseDate", "ExpecteDelivDate", "ConfirmeDelivDate"])
            if key == "milestone":
                date_columns(df, ["ExpectedEndDate"])


class AnalyticsStore:
    def __init__(self) -> None:
        self._dataset: Dataset | None = None
        self._signature: tuple[tuple[str, float, int], ...] | None = None
        self._model: dict[str, Any] | None = None
        self._model_signature: tuple[tuple[str, float, int], ...] | None = None

    def signature(self) -> tuple[tuple[str, float, int], ...]:
        items: list[tuple[str, float, int]] = []
        for filename in CSV_FILES.values():
            path = DATA_DIR / filename
            if path.exists():
                stat = path.stat()
                items.append((filename, stat.st_mtime, stat.st_size))
        return tuple(sorted(items))

    def dataset(self, force: bool = False) -> Dataset:
        signature = self.signature()
        if force or self._dataset is None or signature != self._signature:
            self._dataset = load_dataset()
            self._signature = signature
            self._model = None
            self._model_signature = None
        return self._dataset

    def model(self, force: bool = False) -> dict[str, Any]:
        signature = self.signature()
        if force or self._model is None or signature != self._model_signature:
            self._model = build_model(self.dataset(force=force))
            self._model_signature = signature
        return self._model


def round_float(value: Any, digits: int = 1) -> float:
    if value is None or pd.isna(value):
        return 0.0
    return round(float(value), digits)


def compact_records(df: pd.DataFrame, limit: int | None = None) -> list[dict[str, Any]]:
    if limit is not None:
        df = df.head(limit)
    return df.replace({np.nan: None, pd.NaT: None}).to_dict(orient="records")


def build_model(ds: Dataset) -> dict[str, Any]:
    pt = ds.table("project_time")
    rh = ds.table("resource_hours")
    fp = ds.table("future_planner")
    app = ds.table("appointment")
    absence = ds.table("absence")
    phase = ds.table("phase")
    project = ds.table("project")
    resource = ds.table("resource")
    customer = ds.table("customer")
    sale = ds.table("sale")
    passive = ds.table("passive")
    overheads = ds.table("overheads")
    other_cost = ds.table("other_cost")

    project_dim = project[["IdProject", "ProjectStatusDesc", "ProjectDesc", "ProjectTypeDesc", "IdCustomer", "ProjectManagerName", "IdBusinessUnit", "OpenDate", "CloseDate"]].copy() if not project.empty else pd.DataFrame()
    customer_dim = customer[["IdCustomer", "CustomerName", "CustomerClass", "CustomerProductSector"]] if not customer.empty else pd.DataFrame()
    if not project_dim.empty and not customer_dim.empty:
        project_dim = project_dim.merge(customer_dim, on="IdCustomer", how="left")

    resource_dim = pd.DataFrame()
    if not resource.empty:
        resource_dim = resource[
            ["IdHResource", "Firstname", "Surname", "ChkActive", "ActiveDesc", "ChkInternal", "IsInternal", "IdInternalCompany", "IntCompanyName", "IdArea", "AreaDesc", "IdBusinessUnit", "BusinessUnitDesc", "AnnualCostItem"]
        ].copy()
        resource_dim["ResourceName"] = (resource_dim["Firstname"].fillna("") + " " + resource_dim["Surname"].fillna("")).str.strip()
        resource_dim["AnnualCostItem"] = resource_dim["AnnualCostItem"].map(parse_number)
        resource_dim = pd.concat(
            [
                resource_dim,
                pd.DataFrame(
                    [
                        {
                            "IdHResource": "__UNASSIGNED__",
                            "Firstname": "",
                            "Surname": "",
                            "ChkActive": "1",
                            "ActiveDesc": "Da assegnare",
                            "ChkInternal": "",
                            "IsInternal": "",
                            "IdInternalCompany": "",
                            "IntCompanyName": "",
                            "IdArea": "",
                            "AreaDesc": "Da assegnare",
                            "IdBusinessUnit": "",
                            "BusinessUnitDesc": "",
                            "AnnualCostItem": 0.0,
                            "ResourceName": "Da assegnare",
                        }
                    ]
                ),
            ],
            ignore_index=True,
        )

    actual_by_phase = pd.DataFrame(columns=["IdProjectPhaseHR", "ActualHours", "ActualCost"])
    if not pt.empty:
        actual_by_phase = pt.groupby("IdProjectPhaseHR", as_index=False).agg(ActualHours=("ActualHours", "sum"), ActualCost=("ActualCost", "sum"))

    phase_model = phase.copy()
    if not phase_model.empty:
        phase_model["IdHResource"] = phase_model["IdHResource"].replace("", "__UNASSIGNED__")
        phase_model["ResourceName"] = phase_model["ResourceName"].replace("", "Da assegnare")
        phase_model.loc[phase_model["IdHResource"] == "__UNASSIGNED__", "ResourceName"] = "Da assegnare"
        phase_model = phase_model.merge(actual_by_phase, on="IdProjectPhaseHR", how="left")
        phase_model["ActualHours"] = phase_model["ActualHours"].fillna(0)
        phase_model["ActualCost"] = phase_model["ActualCost"].fillna(0)
        phase_model["ResidualHours"] = (phase_model["ExpectedHours"] - phase_model["ActualHours"]).clip(lower=0)
        phase_model["OverrunHours"] = (phase_model["ActualHours"] - phase_model["ExpectedHours"]).clip(lower=0)
        phase_model["ProgressPct"] = np.where(phase_model["ExpectedHours"] > 0, phase_model["ActualHours"] / phase_model["ExpectedHours"], np.where(phase_model["ActualHours"] > 0, 1, 0))
        phase_model["ProgressPct"] = phase_model["ProgressPct"].clip(upper=1)
        if not project_dim.empty:
            phase_model = phase_model.merge(project_dim, on="IdProject", how="left", suffixes=("", "_Project"))

    project_metrics = build_project_metrics(project_dim, pt, phase_model, sale, passive, overheads, other_cost)
    resource_metrics = build_resource_metrics(resource_dim, rh, fp, app, absence, phase_model)
    monthly = build_monthly(pt, rh, sale, fp, app)
    gantt = build_gantt(phase_model)
    resource_details = build_resource_details(resource_metrics, project_dim, pt, rh, phase_model)

    return {
        "summary": build_summary(ds, pt, rh, fp, app, absence, phase_model, project, resource, sale, passive, overheads, other_cost),
        "monthly": monthly,
        "projects": project_metrics,
        "resources": resource_metrics,
        "resourceDetails": resource_details,
        "gantt": gantt,
    }


def build_summary(ds: Dataset, pt: pd.DataFrame, rh: pd.DataFrame, fp: pd.DataFrame, app: pd.DataFrame, absence: pd.DataFrame, phase: pd.DataFrame, project: pd.DataFrame, resource: pd.DataFrame, sale: pd.DataFrame, passive: pd.DataFrame, overheads: pd.DataFrame, other_cost: pd.DataFrame) -> dict[str, Any]:
    active_resources = int((resource.get("ChkActive", pd.Series(dtype=str)) == "1").sum()) if not resource.empty else 0
    open_projects = int((project.get("ProjectStatusDesc", pd.Series(dtype=str)) == "Aperta").sum()) if not project.empty else 0
    residual = phase["ResidualHours"].sum() if "ResidualHours" in phase else 0
    next_90 = today() + pd.Timedelta(days=90)
    future_capacity = 0.0
    future_committed = 0.0
    if not fp.empty:
        mask = (fp["FutureDate"] >= today()) & (fp["FutureDate"] < next_90)
        future_capacity = fp.loc[mask, "AvailableHours"].sum()
        future_committed = fp.loc[mask, "CommittedHours"].sum()
    revenue = sale["NetAmount"].sum() if "NetAmount" in sale else 0
    external_costs = 0.0
    if "Amount" in passive:
        external_costs += passive["Amount"].sum()
    if "TotalAmountEffective" in overheads:
        external_costs += overheads["TotalAmountEffective"].sum()
    if "EffectiveOtherCost" in other_cost:
        external_costs += other_cost["EffectiveOtherCost"].sum()
    return {
        "loadedAt": ds.loaded_at.isoformat(timespec="seconds"),
        "dataDir": str(ds.data_dir),
        "rows": {key: int(len(value)) for key, value in ds.tables.items()},
        "cards": {
            "actualHours": round_float(pt["ActualHours"].sum() if "ActualHours" in pt else 0),
            "actualCost": round_float(pt["ActualCost"].sum() if "ActualCost" in pt else 0),
            "revenue": round_float(revenue),
            "externalCosts": round_float(external_costs),
            "openProjects": open_projects,
            "activeResources": active_resources,
            "residualHours": round_float(residual),
            "next90FreeCapacity": round_float(future_capacity - future_committed),
        },
    }


def build_project_metrics(project_dim: pd.DataFrame, pt: pd.DataFrame, phase: pd.DataFrame, sale: pd.DataFrame, passive: pd.DataFrame, overheads: pd.DataFrame, other_cost: pd.DataFrame) -> list[dict[str, Any]]:
    base = project_dim.copy() if not project_dim.empty else pd.DataFrame(columns=["IdProject"])
    aggregations = []
    if not pt.empty:
        aggregations.append(pt.groupby("IdProject", as_index=False).agg(ActualHours=("ActualHours", "sum"), ActualCost=("ActualCost", "sum"), LastTimeDate=("ProjectTimeDate", "max")))
    if not phase.empty:
        aggregations.append(phase.groupby("IdProject", as_index=False).agg(ExpectedHours=("ExpectedHours", "sum"), ResidualHours=("ResidualHours", "sum"), OverrunHours=("OverrunHours", "sum"), OpenPhases=("StatusDescription", lambda x: int((x != "Chiusa").sum()))))
    if not sale.empty:
        aggregations.append(sale.groupby("IdProject", as_index=False).agg(Revenue=("NetAmount", "sum")))
    if not passive.empty:
        aggregations.append(passive.groupby("IdProject", as_index=False).agg(PassiveCost=("Amount", "sum")))
    if not overheads.empty:
        aggregations.append(overheads.groupby("IdProject", as_index=False).agg(OverheadsCost=("TotalAmountEffective", "sum")))
    if not other_cost.empty:
        aggregations.append(other_cost.groupby("IdProject", as_index=False).agg(OtherCost=("EffectiveOtherCost", "sum")))
    for agg in aggregations:
        base = base.merge(agg, on="IdProject", how="outer")
    for col in ["ActualHours", "ActualCost", "ExpectedHours", "ResidualHours", "OverrunHours", "OpenPhases", "Revenue", "PassiveCost", "OverheadsCost", "OtherCost"]:
        if col not in base:
            base[col] = 0
        base[col] = base[col].fillna(0)
    base["ExternalCost"] = base["PassiveCost"] + base["OverheadsCost"] + base["OtherCost"]
    base["GrossMargin"] = base["Revenue"] - base["ActualCost"] - base["ExternalCost"]
    base["BurnPct"] = np.where(base["ExpectedHours"] > 0, base["ActualHours"] / base["ExpectedHours"], 0)
    base = base.sort_values(["ProjectStatusDesc", "ResidualHours"], ascending=[True, False])
    return compact_records(base, 500)


def build_resource_metrics(resource_dim: pd.DataFrame, rh: pd.DataFrame, fp: pd.DataFrame, app: pd.DataFrame, absence: pd.DataFrame, phase: pd.DataFrame) -> list[dict[str, Any]]:
    base = resource_dim.copy() if not resource_dim.empty else pd.DataFrame(columns=["IdHResource"])
    if not rh.empty:
        rh_agg = rh.groupby("IdHResource", as_index=False).agg(
            WorkableHours=("WorkableHours", "sum"),
            WorkedHours=("WorkedHours", "sum"),
            CustomerProjectHours=("CustomerProjectHours", "sum"),
            TotalAbsenceHours=("TotalAbsenceHours", "sum"),
        )
        base = base.merge(rh_agg, on="IdHResource", how="outer")
    if not phase.empty:
        ph_agg = phase.groupby("IdHResource", as_index=False).agg(ResidualHours=("ResidualHours", "sum"), PlannedHours=("ExpectedHours", "sum"))
        base = base.merge(ph_agg, on="IdHResource", how="outer")
    if not absence.empty:
        next_90 = today() + pd.Timedelta(days=90)
        mask = (absence["AbsenceDate"] >= today()) & (absence["AbsenceDate"] < next_90)
        ab_agg = absence.loc[mask].groupby("IdHResource", as_index=False).agg(Next90Absence=("AbsenceHours", "sum"))
        base = base.merge(ab_agg, on="IdHResource", how="left")
    if not fp.empty:
        next_90 = today() + pd.Timedelta(days=90)
        mask = (fp["FutureDate"] >= today()) & (fp["FutureDate"] < next_90)
        fp_agg = fp.loc[mask].groupby("IdHResource", as_index=False).agg(Next90Capacity=("AvailableHours", "sum"), Next90Committed=("CommittedHours", "sum"), Next90Free=("FreeHours", "sum"))
        base = base.merge(fp_agg, on="IdHResource", how="outer")
    if not app.empty:
        next_90 = today() + pd.Timedelta(days=90)
        mask = (app["InterventionDate"] >= today()) & (app["InterventionDate"] < next_90) & (app["StatusDesc"].isin(["Confermato", "Pianificato", "Da confermare"]))
        app_agg = app.loc[mask].groupby("IdHResource", as_index=False).agg(Next90Appointments=("InterventionHours", "sum"))
        if not app_agg.empty:
            base = base.merge(app_agg, on="IdHResource", how="left")
    for col in ["WorkableHours", "WorkedHours", "CustomerProjectHours", "TotalAbsenceHours", "ResidualHours", "PlannedHours", "Next90Absence", "Next90Capacity", "Next90Committed", "Next90Free", "Next90Appointments"]:
        if col not in base:
            base[col] = 0
        base[col] = base[col].fillna(0)
    if "ResourceName" not in base:
        base["ResourceName"] = base["IdHResource"]
    base["UtilizationPct"] = np.where(base["WorkableHours"] > 0, base["CustomerProjectHours"] / base["WorkableHours"], 0)
    base["Next90LoadPct"] = np.where(base["Next90Capacity"] > 0, (base["Next90Committed"] + base["ResidualHours"].clip(upper=base["Next90Capacity"])) / base["Next90Capacity"], 0)
    base = base.sort_values(["ResidualHours", "Next90Committed"], ascending=False)
    return compact_records(base, 300)


def build_monthly(pt: pd.DataFrame, rh: pd.DataFrame, sale: pd.DataFrame, fp: pd.DataFrame, app: pd.DataFrame) -> list[dict[str, Any]]:
    frames = []
    if not pt.empty:
        frames.append(pt.groupby("Month", as_index=False).agg(ActualHours=("ActualHours", "sum"), ActualCost=("ActualCost", "sum")))
    if not rh.empty:
        frames.append(rh.groupby("Month", as_index=False).agg(WorkableHours=("WorkableHours", "sum"), WorkedHours=("WorkedHours", "sum"), CustomerProjectHours=("CustomerProjectHours", "sum"), AbsenceHours=("TotalAbsenceHours", "sum")))
    if not sale.empty:
        sale = sale.copy()
        sale["Month"] = month_key(sale["DocumentDate"])
        frames.append(sale.groupby("Month", as_index=False).agg(Revenue=("NetAmount", "sum")))
    if not fp.empty:
        frames.append(fp.groupby("Month", as_index=False).agg(FutureCapacity=("AvailableHours", "sum"), FutureCommitted=("CommittedHours", "sum")))
    if not app.empty:
        frames.append(app.groupby("Month", as_index=False).agg(AppointmentHours=("InterventionHours", "sum")))
    if not frames:
        return []
    monthly = frames[0]
    for frame in frames[1:]:
        monthly = monthly.merge(frame, on="Month", how="outer")
    monthly = monthly.sort_values("Month").fillna(0)
    return compact_records(monthly)


def last_12_month_labels(rh: pd.DataFrame, pt: pd.DataFrame) -> list[str]:
    candidates = []
    if not rh.empty and "HoursReferenceDate" in rh:
        candidates.append(rh["HoursReferenceDate"].max())
    if not pt.empty and "ProjectTimeDate" in pt:
        candidates.append(pt["ProjectTimeDate"].max())
    valid = [value for value in candidates if pd.notna(value)]
    end = min(max(valid), today()) if valid else today()
    return [str(period) for period in pd.period_range(end=end.to_period("M"), periods=12, freq="M")]


def build_resource_details(resources: list[dict[str, Any]], project_dim: pd.DataFrame, pt: pd.DataFrame, rh: pd.DataFrame, phase: pd.DataFrame) -> dict[str, Any]:
    month_labels = last_12_month_labels(rh, pt)
    detail: dict[str, Any] = {}

    rh_month = pd.DataFrame(columns=["IdHResource", "Month", "WorkableHours", "WorkedHours", "CustomerProjectHours", "AbsenceHours"])
    if not rh.empty:
        rh_month = rh.groupby(["IdHResource", "Month"], as_index=False).agg(
            WorkableHours=("WorkableHours", "sum"),
            WorkedHours=("WorkedHours", "sum"),
            CustomerProjectHours=("CustomerProjectHours", "sum"),
            AbsenceHours=("TotalAbsenceHours", "sum"),
        )

    pt_month = pd.DataFrame(columns=["IdHResource", "Month", "ActualHours", "ActualCost"])
    if not pt.empty:
        pt_month = pt.groupby(["IdHResource", "Month"], as_index=False).agg(ActualHours=("ActualHours", "sum"), ActualCost=("ActualCost", "sum"))

    project_actual = pd.DataFrame(columns=["IdHResource", "IdProject", "ActualHours", "ActualCost", "LastTimeDate"])
    if not pt.empty:
        pt_window = pt[pt["Month"].isin(month_labels)].copy()
        project_actual = pt_window.groupby(["IdHResource", "IdProject"], as_index=False).agg(
            ActualHours=("ActualHours", "sum"),
            ActualCost=("ActualCost", "sum"),
            LastTimeDate=("ProjectTimeDate", "max"),
        )

    project_residual = pd.DataFrame(columns=["IdHResource", "IdProject", "ResidualHours", "ExpectedHours", "OpenPhases"])
    if not phase.empty:
        project_residual = phase.groupby(["IdHResource", "IdProject"], as_index=False).agg(
            ResidualHours=("ResidualHours", "sum"),
            ExpectedHours=("ExpectedHours", "sum"),
            OpenPhases=("StatusDescription", lambda x: int((x != "Chiusa").sum())),
        )

    project_frame = project_actual.merge(project_residual, on=["IdHResource", "IdProject"], how="outer")
    if not project_frame.empty and not project_dim.empty:
        project_frame = project_frame.merge(project_dim, on="IdProject", how="left")
    for col in ["ActualHours", "ActualCost", "ResidualHours", "ExpectedHours", "OpenPhases"]:
        if col in project_frame:
            project_frame[col] = project_frame[col].fillna(0)

    phase_columns = [
        "IdProjectPhaseHR",
        "IdHResource",
        "IdProject",
        "ProjectDesc",
        "CustomerName",
        "PhaseHRDescImpromptu",
        "StatusDescription",
        "ExpectedStartDate",
        "ExpectedEndDate",
        "ExpectedHours",
        "ActualHours",
        "ResidualHours",
        "OverrunHours",
        "ProgressPct",
    ]
    phase_frame = pd.DataFrame(columns=phase_columns)
    if not phase.empty:
        phase_frame = phase.copy()
        relevant = (phase_frame["StatusDescription"] != "Chiusa") | (phase_frame["ResidualHours"] > 0) | (phase_frame["OverrunHours"] > 0)
        phase_frame = phase_frame.loc[relevant].copy()
        for col in phase_columns:
            if col not in phase_frame:
                phase_frame[col] = None
        phase_frame = phase_frame[phase_columns].sort_values(["ExpectedStartDate", "IdProject"])
        for col in ["ExpectedStartDate", "ExpectedEndDate"]:
            phase_frame[col] = phase_frame[col].map(lambda x: x.date().isoformat() if pd.notna(x) else None)

    resource_ids = [row.get("IdHResource") for row in resources if row.get("IdHResource")]
    for resource_id in resource_ids:
        months = pd.DataFrame({"Month": month_labels})
        res_rh = rh_month[rh_month["IdHResource"] == resource_id].drop(columns=["IdHResource"], errors="ignore")
        res_pt = pt_month[pt_month["IdHResource"] == resource_id].drop(columns=["IdHResource"], errors="ignore")
        months = months.merge(res_rh, on="Month", how="left").merge(res_pt, on="Month", how="left").fillna(0)
        months["UtilizationPct"] = np.where(months["WorkableHours"] > 0, months["CustomerProjectHours"] / months["WorkableHours"], 0)

        projects = project_frame[project_frame["IdHResource"] == resource_id].copy() if not project_frame.empty else pd.DataFrame()
        if not projects.empty:
            projects = projects[(projects["ActualHours"] > 0) | (projects["ResidualHours"] > 0)].copy()
            projects["LastTimeDate"] = projects["LastTimeDate"].map(lambda x: x.date().isoformat() if pd.notna(x) else None)
            projects = projects.sort_values(["ResidualHours", "ActualHours"], ascending=False)

        phases = phase_frame[phase_frame["IdHResource"] == resource_id].copy() if not phase_frame.empty else pd.DataFrame()
        detail[resource_id] = {
            "months": compact_records(months),
            "projects": compact_records(projects, 80) if not projects.empty else [],
            "phases": compact_records(phases, 120) if not phases.empty else [],
        }
    return detail


def build_gantt(phase: pd.DataFrame) -> list[dict[str, Any]]:
    if phase.empty:
        return []
    gantt = phase.copy()
    gantt["StartDate"] = gantt["ExpectedStartDate"].fillna(gantt["EffectiveStartDate"])
    gantt["EndDate"] = gantt["ExpectedEndDate"].fillna(gantt["EffectiveEndDate"])
    gantt = gantt[gantt["StartDate"].notna() | gantt["EndDate"].notna()]
    gantt["StartDate"] = gantt["StartDate"].fillna(gantt["EndDate"])
    gantt["EndDate"] = gantt["EndDate"].fillna(gantt["StartDate"])
    relevant = (gantt["StatusDescription"] != "Chiusa") | (gantt["ResidualHours"] > 0)
    gantt = gantt.loc[relevant].copy()
    gantt = gantt.sort_values(["StartDate", "IdProject", "ProjectPhaseHRow"])
    columns = [
        "IdProjectPhaseHR",
        "IdProject",
        "ProjectDesc",
        "ProjectStatusDesc",
        "CustomerName",
        "IdHResource",
        "ResourceName",
        "HRoleDescription",
        "PhaseHRDescImpromptu",
        "StatusDescription",
        "StartDate",
        "EndDate",
        "ExpectedHours",
        "ActualHours",
        "ResidualHours",
        "OverrunHours",
        "ProgressPct",
    ]
    for col in columns:
        if col not in gantt:
            gantt[col] = None
    result = gantt[columns].head(1200).copy()
    for col in ["StartDate", "EndDate"]:
        result[col] = result[col].map(lambda x: x.date().isoformat() if pd.notna(x) else None)
    return compact_records(result)


STORE = AnalyticsStore()
