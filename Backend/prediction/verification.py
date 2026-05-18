import math
from typing import Dict, Tuple, Any

# Define the expected attributes based on the UCI Water Treatment Plant dataset
EXPECTED_ATTRIBUTES = [
    "Q-E", "ZN-E", "PH-E", "DBO-E", "DQO-E", "SS-E", "SSV-E", "SED-E", "COND-E",
    "PH-P", "DBO-P", "SS-P", "SSV-P", "SED-P", "COND-P",
    "PH-D", "DBO-D", "DQO-D", "SS-D", "SSV-D", "SED-D", "COND-D",
    "PH-S", "DBO-S", "DQO-S", "SS-S", "SSV-S", "SED-S", "COND-S",
    "RD-DBO-P", "RD-SS-P", "RD-SED-P", "RD-DBO-S", "RD-DQO-S",
    "RD-DBO-G", "RD-DQO-G", "RD-SS-G", "RD-SED-G"
]

def validate_water_treatment_data(data_instance: Dict[str, Any]) -> Tuple[bool, str]:
    """
    Validates a single instance of water treatment plant data against appropriate expected bounds.
    
    Args:
        data_instance: A dictionary where keys are feature names and values are the readings.
        
    Returns:
        A tuple (is_valid, reason).
        is_valid is True if the data passes all checks, False otherwise.
        reason provides an explanation if the data is invalid.
    """
    # 1. Check for missing attributes
    missing_attrs = [attr for attr in EXPECTED_ATTRIBUTES if attr not in data_instance]
    if missing_attrs:
        return False, f"Missing expected attributes: {', '.join(missing_attrs)}"
        
    # 2. Validate each attribute's value based on domain knowledge
    for attr, value in data_instance.items():
        if value is None or (isinstance(value, str) and value.strip() == '?'):
            # The UCI dataset often uses '?' for missing data. We skip bounding checks for missing data.
            # If the application requires strict non-null values, this could be changed to return False.
            continue 
            
        try:
            val = float(value)
        except ValueError:
            return False, f"Attribute {attr} has non-numeric value: {value}"
            
        if math.isnan(val):
            continue
            
        # Specific bounds checking for the appropriate point
        if "PH" in attr:
            # pH should be between 0 and 14
            if not (0 <= val <= 14):
                return False, f"Invalid pH value for {attr}: {val}. Expected between 0 and 14."
        elif "RD" in attr:
            # Performance reductions are typically percentages (0 to 100), 
            # though they can occasionally be slightly negative due to measurement noise or process upset.
            # We enforce a realistic boundary.
            if not (-100 <= val <= 200):
                return False, f"Anomalous performance reduction for {attr}: {val}%. Expected a reasonable percentage value."
        else:
            # Flow, solids, oxygen demand, conductivity, zinc should not be negative
            if val < 0:
                return False, f"Negative value not allowed for {attr}: {val}. Physical measurements must be >= 0."
                
    return True, "Data is valid."

from typing import Dict, Any, Tuple

# Human-readable attribute names
ATTRIBUTE_NAMES = {
    "Q-E": "Influent Flow Rate",
    "ZN-E": "Zinc Concentration (Influent)",
    "PH-E": "Influent pH",
    "DBO-E": "Influent BOD",
    "DQO-E": "Influent COD",
    "SS-E": "Influent Suspended Solids",
    "SSV-E": "Influent Volatile Suspended Solids",
    "SED-E": "Influent Sediments",
    "COND-E": "Influent Conductivity",

    "PH-P": "Primary Treatment pH",
    "DBO-P": "Primary Treatment BOD",
    "SS-P": "Primary Treatment Suspended Solids",
    "SSV-P": "Primary Treatment Volatile Suspended Solids",
    "SED-P": "Primary Treatment Sediments",
    "COND-P": "Primary Treatment Conductivity",

    "PH-D": "Secondary Treatment pH",
    "DBO-D": "Secondary Treatment BOD",
    "DQO-D": "Secondary Treatment COD",
    "SS-D": "Secondary Treatment Suspended Solids",
    "SSV-D": "Secondary Treatment Volatile Suspended Solids",
    "SED-D": "Secondary Treatment Sediments",
    "COND-D": "Secondary Treatment Conductivity",

    "PH-S": "Final Effluent pH",
    "DBO-S": "Final Effluent BOD",
    "DQO-S": "Final Effluent COD",
    "SS-S": "Final Effluent Suspended Solids",
    "SSV-S": "Final Effluent Volatile Suspended Solids",
    "SED-S": "Final Effluent Sediments",
    "COND-S": "Final Effluent Conductivity",

    "RD-DBO-P": "Primary BOD Removal Efficiency",
    "RD-SS-P": "Primary Suspended Solids Removal Efficiency",
    "RD-SED-P": "Primary Sediment Removal Efficiency",

    "RD-DBO-S": "Final BOD Removal Efficiency",
    "RD-DQO-S": "Final COD Removal Efficiency",

    "RD-DBO-G": "Global BOD Removal Efficiency",
    "RD-DQO-G": "Global COD Removal Efficiency",
    "RD-SS-G": "Global Suspended Solids Removal Efficiency",
    "RD-SED-G": "Global Sediment Removal Efficiency",
}


def validate_wastewater_treatment_data(data_instance: Dict[str, Any]) -> Tuple[bool, str]:
    """
    Validate wastewater treatment data against UK industrial
    wastewater discharge standards.

    Returns:
        (True, "Valid")
        OR
        (False, "Reason(s) for failure")
    """

    issues = []

    # -----------------------------
    # Required attributes check
    # -----------------------------
    expected_attributes = list(ATTRIBUTE_NAMES.keys())

    for attr in expected_attributes:
        if attr not in data_instance:
            issues.append(
                f"Missing required attribute: "
                f"{ATTRIBUTE_NAMES[attr]}"
            )

    if issues:
        return False, "; ".join(issues)

    # -----------------------------
    # Final discharge compliance
    # (main legal limits)
    # -----------------------------

    # pH (UK typical: 6–9)
    ph = data_instance["PH-S"]
    if not (6.0 <= ph <= 9.0):
        issues.append(
            f"{ATTRIBUTE_NAMES['PH-S']} "
            f"out of range ({ph}); must be 6.0–9.0"
        )

    # BOD (≤ 50 mg/L)
    bod = data_instance["DBO-S"]
    if bod > 50:
        issues.append(
            f"{ATTRIBUTE_NAMES['DBO-S']} "
            f"too high ({bod} mg/L); max 50 mg/L"
        )

    # COD (≤ 250 mg/L)
    cod = data_instance["DQO-S"]
    if cod > 250:
        issues.append(
            f"{ATTRIBUTE_NAMES['DQO-S']} "
            f"too high ({cod} mg/L); max 250 mg/L"
        )

    # Suspended Solids (≤ 35 mg/L)
    ss = data_instance["SS-S"]
    if ss > 35:
        issues.append(
            f"{ATTRIBUTE_NAMES['SS-S']} "
            f"too high ({ss} mg/L); max 35 mg/L"
        )

    # Sediments (engineering assumption)
    sed = data_instance["SED-S"]
    if sed > 50:
        issues.append(
            f"{ATTRIBUTE_NAMES['SED-S']} "
            f"too high ({sed}); max 50"
        )

    # -----------------------------
    # Process sanity checks
    # -----------------------------

    # Treatment pH should stay plausible
    for stage in ["PH-E", "PH-P", "PH-D"]:
        value = data_instance[stage]
        if not (5.5 <= value <= 10.0):
            issues.append(
                f"{ATTRIBUTE_NAMES[stage]} "
                f"abnormal ({value}); expected 5.5–10.0"
            )

    # Removal efficiencies should be 0–100%
    removal_keys = [
        "RD-DBO-P",
        "RD-SS-P",
        "RD-SED-P",
        "RD-DBO-S",
        "RD-DQO-S",
        "RD-DBO-G",
        "RD-DQO-G",
        "RD-SS-G",
        "RD-SED-G"
    ]

    for key in removal_keys:
        val = data_instance[key]
        if not (0 <= val <= 100):
            issues.append(
                f"{ATTRIBUTE_NAMES[key]} "
                f"invalid ({val}%); must be 0–100%"
            )

    # Conductivity cannot be negative
    for key in ["COND-E", "COND-P", "COND-D", "COND-S"]:
        val = data_instance[key]
        if val < 0:
            issues.append(
                f"{ATTRIBUTE_NAMES[key]} "
                f"cannot be negative"
            )

    # Solids and concentrations cannot be negative
    for key in data_instance:
        if any(
            x in key
            for x in ["DBO", "DQO", "SS", "SSV", "SED", "ZN"]
        ):
            if data_instance[key] < 0:
                issues.append(
                    f"{ATTRIBUTE_NAMES.get(key, key)} "
                    f"cannot be negative"
                )

    # -----------------------------
    # Final result
    # -----------------------------
    if issues:
        return False, "; ".join(issues)

    return True, "Valid: all values comply with UK industrial wastewater discharge standards."

if __name__ == "__main__":
    # Example usage:
    # A valid mock instance
    valid_data = {
        "Q-E": 44101, "ZN-E": 1.5, "PH-E": 7.8, "DBO-E": 188, "DQO-E": 405, "SS-E": 174, "SSV-E": 69.4, "SED-E": 5, "COND-E": 1048,
        "PH-P": 7.8, "DBO-P": 189, "SS-P": 150, "SSV-P": 68.7, "SED-P": 4.5, "COND-P": 1045,
        "PH-D": 7.8, "DBO-D": 120, "DQO-D": 265, "SS-D": 100, "SSV-D": 70, "SED-D": 1.5, "COND-D": 1055,
        "PH-S": 7.7, "DBO-S": 15, "DQO-S": 58, "SS-S": 15, "SSV-S": 75, "SED-S": 0.1, "COND-S": 1045,
        "RD-DBO-P": 0, "RD-SS-P": 13.8, "RD-SED-P": 10, "RD-DBO-S": 87.5, "RD-DQO-S": 78.1,
        "RD-DBO-G": 92.1, "RD-DQO-G": 85.7, "RD-SS-G": 91.4, "RD-SED-G": 98
    }

    is_valid, reason = validate_water_treatment_data(valid_data)
    print(f"Test 1 (Valid Data) -> Valid: {is_valid}, Reason: {reason}")

    # An invalid mock instance (negative flow)
    invalid_data = valid_data.copy()
    invalid_data["Q-E"] = -100
    is_valid, reason = validate_water_treatment_data(invalid_data)
    print(f"Test 2 (Negative Flow) -> Valid: {is_valid}, Reason: {reason}")

    # An invalid mock instance (pH out of bounds)
    invalid_data_2 = valid_data.copy()
    invalid_data_2["PH-S"] = 15.5
    is_valid, reason = validate_water_treatment_data(invalid_data_2)
    print(f"Test 3 (pH out of bounds) -> Valid: {is_valid}, Reason: {reason}")
    
    # An invalid mock instance (missing parameter)
    invalid_data_3 = valid_data.copy()
    del invalid_data_3["COND-S"]
    is_valid, reason = validate_water_treatment_data(invalid_data_3)
    print(f"Test 4 (Missing Param) -> Valid: {is_valid}, Reason: {reason}")
