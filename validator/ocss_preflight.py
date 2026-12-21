#!/usr/bin/env python3
"""
OCSS Executable Compliance Pre-Flight Validator (v0.5.0).
Deterministic, zero-dependency validator executing real OCSS breaking-change rules
across JP, DE, BE, FR, PL, IT, KR, UK, AU, and global e-commerce payouts.
"""

from __future__ import annotations

import re
from datetime import date
from typing import Any, Dict, List


def _parse_iso(d: str) -> date:
    return date.fromisoformat(str(d)[:10])


def preflight_validate(region: str, payload: Dict[str, Any]) -> Dict[str, Any]:
    reg = str(region or "").upper().strip()
    errors: List[Dict[str, str]] = []
    warnings: List[Dict[str, str]] = []
    computed: Dict[str, Any] = {}

    def err(rule_id: str, code: str, msg: str):
        errors.append({"rule_id": rule_id, "code": code, "message": msg})

    def warn(rule_id: str, code: str, msg: str):
        warnings.append({"rule_id": rule_id, "code": code, "message": msg})

    if reg == "JP":
        # OCSS-BC-017: Japan QIS FY2026 Reform (70% Oct 2026–Sep 2028, JPY 100M cap, T+13)
        t_num = str(payload.get("t_number") or "").strip()
        inv_date = _parse_iso(payload.get("invoice_date", "2026-11-01"))
        annual_spend = int(payload.get("annual_unregistered_spend_jpy") or 0)
        if t_num:
            if not re.match(r"^T\d{13}$", t_num):
                err("OCSS-BC-017", "JP_INVALID_T_NUMBER", f"Invalid QIS T-number '{t_num}'; must match ^T\\d{{13}}$.")
            else:
                computed["input_tax_credit_rate"] = 1.0
        else:
            if inv_date < date(2026, 10, 1):
                rate = 0.80
            elif inv_date <= date(2028, 9, 30):
                rate = 0.70  # FY2026 tax reform revision (NOT 50%)
            elif inv_date <= date(2030, 9, 30):
                rate = 0.50
            elif inv_date <= date(2031, 9, 30):
                rate = 0.30
            else:
                rate = 0.0
            computed["input_tax_credit_rate"] = rate
            computed["annual_unregistered_cap_jpy"] = 100_000_000 if inv_date >= date(2026, 10, 1) else 1_000_000_000
            if inv_date >= date(2026, 10, 1) and annual_spend > 100_000_000:
                err("OCSS-BC-017", "JP_EXCEEDS_100M_CAP", "Unregistered vendor purchases exceed FY2026 JPY 100M annual transitional cap.")
            else:
                warn("OCSS-BC-017", "JP_UNREGISTERED_TRANSITIONAL", f"Unregistered supplier: transitional credit is {int(rate*100)}% under FY2026 reform.")

    elif reg == "DE":
        # OCSS-BC-006 & OCSS-BC-007: XRechnung 3.0.2 & 2027-01-01 mandate
        if not payload.get("buyer_reference"):
            err("OCSS-BC-006", "BR-DE-15", "Missing BuyerReference (BT-10).")
        if not payload.get("seller_endpoint_email") or not payload.get("buyer_endpoint_email"):
            err("OCSS-BC-006", "BT-34/BT-49", "Seller (BT-34) and Buyer (BT-49) electronic addresses are fatal requirements in XRechnung 3.0.2.")
        if not (payload.get("seller_contact_name") and payload.get("seller_contact_phone") and payload.get("seller_contact_email")):
            err("OCSS-BC-006", "BR-DE-2", "Seller Contact requires all 3 fields: name, phone, and email.")
        inv_date = _parse_iso(payload.get("invoice_date", "2027-01-02"))
        if inv_date > date(2027, 7, 31):
            warn("OCSS-BC-007", "DE_XRECHNUNG_4_0_REQUIRED", "XRechnung 3.0.2 validity ends 2027-07-31; migrate to XRechnung 4.0.")

    elif reg == "BE":
        # OCSS-BC-010: Belgium Peppol BIS 3.0 prefers 0208 (KBO/CBE) over 9925
        scheme = str(payload.get("peppol_scheme_id") or "").strip()
        if scheme == "9925":
            err("OCSS-BC-010", "BE_PREFER_0208_KBO", "Belgian Peppol primary Participant ID must be schemeID '0208' (KBO/CBE), not '9925' (VAT) alone.")
        elif scheme != "0208":
            err("OCSS-BC-010", "BE_INVALID_SCHEME", f"Unsupported Belgian Peppol schemeID '{scheme}'; use '0208'.")

    elif reg == "FR":
        # OCSS-BC-009: France Factur-X / PA SIREN
        siren = str(payload.get("siren") or "").strip()
        if not re.match(r"^\d{9}$", siren):
            err("OCSS-BC-009", "FR_MISSING_SIREN", "French domestic B2B Factur-X/PA invoices require a valid 9-digit SIREN.")

    elif reg == "PL":
        # OCSS-BC-014: Poland KSeF FA(3) mandatory since 2026-02-01
        schema_ver = str(payload.get("schema_version") or "").upper()
        inv_date = _parse_iso(payload.get("invoice_date", "2026-03-01"))
        if inv_date >= date(2026, 2, 1) and schema_ver != "FA(3)":
            err("OCSS-BC-014", "PL_KSEF_FA2_RETIRED", f"Schema '{schema_ver}' is retired as of 2026-02-01; KSeF requires FA(3).")
        if not (payload.get("podmiot2_jst") is not None and payload.get("podmiot2_gv") is not None):
            err("OCSS-BC-014", "PL_KSEF_MISSING_JST_GV", "KSeF FA(3) requires JST and GV flags inside Podmiot2.")

    elif reg == "IT":
        # OCSS-BC-019: Italy FatturaPA v1.9.1 hard cut-off 2026-05-15
        ver = str(payload.get("fatturapa_version") or "")
        inv_date = _parse_iso(payload.get("invoice_date", "2026-06-01"))
        if inv_date >= date(2026, 5, 15) and ver != "1.9.1":
            err("OCSS-BC-019", "IT_FATTURAPA_PRE_1_9_1_REJECTED", f"FatturaPA '{ver}' is rejected by SdI since 2026-05-15; v1.9.1 is mandatory.")
        days_since = int(payload.get("days_since_taxable_event") or 0)
        if days_since > 12:
            err("OCSS-BC-019", "IT_SDI_12_DAY_BREACH", "Immediate FatturaPA transmission exceeded 12-day statutory window.")

    elif reg == "KR":
        # OCSS-BC-016: Korea NTS Hometax e-tax invoice (>=80M KRW, 10th of next month)
        is_corp = bool(payload.get("is_corporation", False))
        prior_rev = int(payload.get("prior_year_supply_krw") or 0)
        supply_d = _parse_iso(payload.get("supply_date", "2026-11-20"))
        issue_d = _parse_iso(payload.get("issue_date", "2026-12-10"))
        mandatory = is_corp or prior_rev >= 80_000_000
        computed["etax_mandatory"] = mandatory
        # Deadline: 10th of next month
        ny, nm = (supply_d.year + 1, 1) if supply_d.month == 12 else (supply_d.year, supply_d.month + 1)
        deadline = date(ny, nm, 10)
        computed["issuance_deadline"] = deadline.isoformat()
        if mandatory and issue_d > deadline:
            err("OCSS-BC-016", "KR_LATE_ISSUANCE_1PCT", f"Issued {issue_d} after deadline {deadline}: 1% late issuance penalty risk (2% if past VAT period).")

    elif reg == "UK":
        # OCSS-BC-015: UK HMRC MTD ITSA tiered thresholds
        gross = float(payload.get("qualifying_gross_gbp") or 0)
        tax_year = str(payload.get("tax_year") or "2026-27")
        thresh = 50000 if tax_year == "2026-27" else (30000 if tax_year == "2027-28" else 20000)
        mandatory = gross > thresh
        computed["mtd_itsa_mandatory"] = mandatory
        computed["threshold_gbp"] = thresh
        if mandatory:
            computed["quarterly_deadlines"] = ["2026-08-07", "2026-11-07", "2027-02-07", "2027-05-07"]
            warn("OCSS-BC-015", "UK_MTD_QUARTERLY_REQUIRED", f"Qualifying income GBP {gross:,.0f} > GBP {thresh:,}: quarterly MTD software updates required.")

    elif reg == "AU":
        # OCSS-BC-018: Australia ATO GST/BAS
        turnover = float(payload.get("gst_turnover_aud") or 0)
        q = int(payload.get("ato_quarter") or 2)
        due_map = {1: "10-28", 2: "02-28", 3: "04-28", 4: "07-28"}
        computed["gst_registration_mandatory"] = turnover >= 75000
        computed["bas_cycle"] = "MONTHLY" if turnover >= 20_000_000 else ("QUARTERLY" if turnover >= 75000 else "VOLUNTARY")
        computed["quarterly_due_mmdd"] = due_map.get(q, "02-28")

    elif reg == "SG":
        # OCSS-BC-020: Singapore IRAS GST InvoiceNow
        is_ovr = bool(payload.get("is_overseas_ovr", False))
        vol_date = payload.get("voluntary_gst_apply_date")
        supplies_2025 = float(payload.get("annual_supplies_2025_sgd") or 0)
        has_peppol = bool(payload.get("has_invoicenow_peppol_id", False))
        if is_ovr:
            computed["invoicenow_mandatory"] = False
            computed["exempt_reason"] = "OVERSEAS_OVR_EXEMPT"
        elif vol_date and _parse_iso(vol_date) >= date(2026, 4, 1):
            computed["invoicenow_mandatory"] = True
            computed["mandatory_from"] = "EFFECTIVE_GST_REG_DATE"
            if not has_peppol:
                err("OCSS-BC-020", "SG_INVOICENOW_REQUIRED", "Voluntary GST applicants on/after 2026-04-01 must adopt IRAS GST InvoiceNow (Peppol).")
        else:
            phase = "2028-04-01" if supplies_2025 <= 200_000 else ("2029-04-01" if supplies_2025 <= 1_000_000 else ("2030-04-01" if supplies_2025 <= 4_000_000 else "2031-04-01"))
            computed["invoicenow_mandatory_from"] = phase

    elif reg == "MY":
        # OCSS-BC-021: Malaysia LHDN MyInvois (RM 3M exemption from 2026-09-01, >RM 10k individual, 72h lock)
        turnover = float(payload.get("annual_turnover_myr") or 0)
        related_ge_3m = bool(payload.get("related_entity_ge_3m_myr", False))
        exempt = turnover < 3_000_000 and not related_ge_3m
        computed["myinvois_exempt"] = exempt
        if not exempt:
            tx_amt = float(payload.get("transaction_amount_myr") or 0)
            if payload.get("is_consolidated", False) and tx_amt > 10_000:
                err("OCSS-BC-021", "MY_INDIVIDUAL_OVER_10K", "Consolidated e-invoices are prohibited for single transactions >RM 10,000.")
            hours = float(payload.get("hours_since_validation") or 0)
            if payload.get("action") in ("cancel", "reject") and hours > 72:
                err("OCSS-BC-021", "MY_72H_LOCKED", "MyInvois e-invoice locks permanently 72 hours after validation; issue a credit/debit note instead.")

    elif reg == "BR":
        # OCSS-BC-022: Brazil NF-e NT 2025.002-RTC (IBS/CBS mandatory & 2027-01-01 CBS 10.4% step-up)
        d = _parse_iso(payload.get("issue_date", "2026-12-19"))
        regime = str(payload.get("tax_regime", "CRT3")).upper()
        has_group = bool(payload.get("has_ibscbs_group", False))
        cbs = payload.get("cbs_rate_pct")
        ibs = payload.get("ibs_rate_pct")
        if regime == "CRT3" and d >= date(2026, 8, 3) and not has_group:
            err("OCSS-BC-022", "BR_NFE_MISSING_IBSCBS_GROUP", "Regular-regime (CRT 3) NF-e on/after 2026-08-03 must include the NT 2025.002-RTC IBS/CBS XML group.")
        expected_cbs = 10.4 if d >= date(2027, 1, 1) else 0.9
        expected_ibs = 0.1
        computed["expected_cbs_rate_pct"] = expected_cbs
        computed["expected_ibs_rate_pct"] = expected_ibs
        if cbs is not None and abs(float(cbs) - expected_cbs) > 1e-6:
            code = "BR_2027_CBS_RATE_MISMATCH" if d >= date(2027, 1, 1) else "BR_2026_CBS_TEST_RATE_MISMATCH"
            err("OCSS-BC-022", code, f"CBS rate {cbs}% does not match required {expected_cbs}% for {d.isoformat()}.")
        if ibs is not None and abs(float(ibs) - expected_ibs) > 1e-6:
            err("OCSS-BC-022", "BR_IBS_RATE_MISMATCH", f"IBS rate {ibs}% does not match required {expected_ibs}%.")

    elif reg == "MX":
        # OCSS-BC-023: Mexico SAT CFDI 4.0 2026 tax reform cancellation deadline & 72h acceptance
        motivo = str(payload.get("motivo_code", "02"))
        if motivo not in {"01", "02", "03", "04"}:
            err("OCSS-BC-023", "MX_INVALID_MOTIVO_CODE", f"CFDI cancellation motivo '{motivo}' must be one of 01, 02, 03, 04.")
        issue_d = _parse_iso(payload.get("issue_date", "2026-10-01"))
        cancel_d = _parse_iso(payload.get("cancel_date", "2026-12-19"))
        entity = str(payload.get("taxpayer_type", "persona_moral")).lower()
        deadline = date(issue_d.year + 1, 3, 31) if entity == "persona_moral" else date(issue_d.year + 1, 4, 30)
        computed["cancellation_deadline"] = deadline.isoformat()
        if cancel_d > deadline:
            err("OCSS-BC-023", "MX_CFDI_CANCEL_DEADLINE_EXCEEDED", f"Cancel date {cancel_d.isoformat()} exceeds statutory ISR filing deadline {deadline.isoformat()} for {entity}.")
        total_mxn = float(payload.get("total_mxn") or 0)
        exempt_accept = (
            total_mxn <= 1000.0
            or bool(payload.get("within_1_business_day", False))
            or bool(payload.get("is_foreign_recipient", False))
            or str(payload.get("recipient_rfc", "")).upper() == "XAXX010101000"
        )
        computed["requires_recipient_acceptance_72h"] = not exempt_accept

    elif reg == "CA":
        # OCSS-BC-024: Canada CRA CAD 30k small-supplier threshold & Nova Scotia 14% HST cut (2025-04-01)
        single_q = float(payload.get("single_quarter_cad") or 0)
        rolling_4q = float(payload.get("rolling_4q_cad") or 0)
        reg_req = single_q > 30000.0 or rolling_4q > 30000.0
        computed["gst_hst_registration_required"] = reg_req
        computed["registration_trigger"] = "IMMEDIATE_ON_TRIGGERING_SALE" if single_q > 30000.0 else ("END_OF_FOLLOWING_MONTH" if rolling_4q > 30000.0 else "SMALL_SUPPLIER_EXEMPT")
        if reg_req:
            computed["registration_window_days"] = 29
        prov = str(payload.get("province", "ON")).upper()
        expected_map = {"NS": 14.0, "ON": 13.0, "NB": 15.0, "NL": 15.0, "PE": 15.0}
        expected_rate = expected_map.get(prov, 5.0)
        computed["expected_gst_hst_rate_pct"] = expected_rate
        charged = payload.get("charged_rate_pct")
        if charged is not None and abs(float(charged) - expected_rate) > 1e-6:
            if prov == "NS" and abs(float(charged) - 15.0) < 1e-6:
                err("OCSS-BC-024", "CA_NS_HST_RATE_OUTDATED_14PCT", "Nova Scotia HST dropped from 15% to 14% on 2025-04-01; update tax table to 14%.")
            else:
                err("OCSS-BC-024", "CA_GST_HST_RATE_MISMATCH", f"Province {prov} requires {expected_rate}% GST/HST, got {charged}%.")

    elif reg == "IN":
        # OCSS-BC-025: India GST e-Invoice (>INR 5 Cr mandatory IRN; >=INR 10 Cr 30-day IRP hard block)
        aato = float(payload.get("pan_aato_inr_crore") or 0)
        is_b2c = bool(payload.get("is_b2c", False))
        days_old = int(payload.get("days_since_doc_date") or 0)
        irn_req = (aato > 5.0) and (not is_b2c)
        computed["irn_mandatory"] = irn_req
        computed["irp_30day_block_applies"] = irn_req and (aato >= 10.0)
        if computed["irp_30day_block_applies"] and days_old > 30:
            err("OCSS-BC-025", "IN_IRP_30DAY_LIMIT_EXCEEDED", f"AATO INR {aato} Cr issuer cannot report document {days_old} days old (>30-day IRP hard block since 2025-04-01).")

    elif reg == "SA":
        # OCSS-BC-026: Saudi Arabia ZATCA Fatoora Phase 2 (Wave 24 >375k active, Wave 25 >187.5k by 2027-02-01)
        rev = float(payload.get("max_vat_revenue_2022_2025_sar") or 0)
        d = _parse_iso(payload.get("issue_date", "2026-12-19"))
        in_scope = (rev > 375_000) or (rev > 187_500 and d >= date(2027, 2, 1))
        computed["zatca_phase2_wave"] = "WAVE_24_OR_EARLIER" if rev > 375_000 else ("WAVE_25_2027_02_01" if rev > 187_500 else "FUTURE_WAVE")
        computed["zatca_phase2_mandatory"] = in_scope
        if in_scope:
            inv_type = str(payload.get("invoice_type", "B2B")).upper()
            if inv_type in ("B2B", "B2G") and not bool(payload.get("has_zatca_clearance", False)):
                err("OCSS-BC-026", "SA_ZATCA_B2B_UNCLEARED", "ZATCA Phase 2 B2B/B2G invoices require real-time Fatoora clearance prior to delivery.")
            if inv_type == "B2C" and float(payload.get("hours_since_issue") or 0) > 24.0:
                err("OCSS-BC-026", "SA_ZATCA_B2C_24H_OVERDUE", "ZATCA Phase 2 B2C simplified invoices must be reported to Fatoora within 24 hours of issuance.")

    elif reg == "ES":
        # OCSS-BC-027: Spain AEAT Veri*Factu (2027-01-01 corporate / 2027-07-01 self-employed; TicketBAI exempt)
        region_code = str(payload.get("region_code", "COMMON")).upper()
        if region_code in ("BASQUE", "NAVARRA"):
            computed["verifactu_regime"] = "EXEMPT_TICKETBAI"
        else:
            taxpayer = str(payload.get("taxpayer_type", "corporate")).lower()
            deadline = date(2027, 1, 1) if taxpayer == "corporate" else date(2027, 7, 1)
            d = _parse_iso(payload.get("issue_date", "2026-12-19"))
            computed["verifactu_statutory_deadline"] = deadline.isoformat()
            computed["boe_oct2028_delay_watch"] = True
            if d >= deadline and not bool(payload.get("has_hash_chain_and_qr", False)):
                err("OCSS-BC-027", "ES_VERIFACTU_NONCOMPLIANT_SIF", f"Veri*Factu chained-hash + QR required on/after {deadline.isoformat()} (statutory fine up to EUR 50,000/yr).")
            if bool(payload.get("is_simplified_invoice", False)) and float(payload.get("amount_eur") or 0) > 400.0:
                err("OCSS-BC-027", "ES_SIMPLIFIED_OVER_400_EUR", "General simplified invoices in Spain cannot exceed EUR 400.")

    elif reg == "GLOBAL":
        # OCSS-BC-002 & OCSS-BC-005
        currencies = set(payload.get("payout_currencies") or [])
        if len(currencies) > 1:
            err("OCSS-BC-002", "CURRENCY_MISMATCH", f"Single payout contains multiple currencies: {sorted(currencies)} (possible Shop Cash store-currency quirk).")
        xero_lines = int(payload.get("xero_journal_lines") or 0)
        if xero_lines > 300:
            warn("OCSS-BC-005", "XERO_300_LINE_SPLIT", f"{xero_lines} lines exceed Xero's 300-line import cap; split at whole-journal boundaries.")
    else:
        err("OCSS-SYSTEM", "UNSUPPORTED_REGION", f"Region '{reg}' not supported yet. Supported: JP, DE, BE, FR, PL, IT, KR, UK, AU, SG, MY, BR, MX, CA, IN, SA, ES, GLOBAL.")

    return {
        "region": reg,
        "valid": len(errors) == 0,
        "error_count": len(errors),
        "warning_count": len(warnings),
        "errors": errors,
        "warnings": warnings,
        "computed": computed,
    }
