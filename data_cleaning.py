
import pandas as pd
import re

def load_scholarships():

    df = pd.read_csv("scholarships.csv", encoding="utf-8-sig")

    # Clean column headings
    df.columns = [
        re.sub(r"[^a-z0-9]+", "_", str(col).strip().lower()).strip("_")
        for col in df.columns
    ]

    # Match common alternative column names
    aliases = {
        "scholarship": ["scholarship_name", "name", "scheme_name"],
        "education": ["education_level", "qualification"],
        "min_marks": ["minimum_marks", "marks", "min_percentage", "minimum_percentage"],
        "max_income": ["maximum_income", "family_income", "income_limit"],
        "state": ["location", "eligible_state"],
        "amount": ["scholarship_amount", "award_amount"],
        "description": ["details", "about"]
    }

    for correct_name, alternatives in aliases.items():
        if correct_name not in df.columns:
            for alternative in alternatives:
                if alternative in df.columns:
                    df.rename(columns={alternative: correct_name}, inplace=True)
                    break

    required = [
        "scholarship",
        "education",
        "min_marks",
        "max_income",
        "state",
        "amount",
        "description"
    ]

    missing = [col for col in required if col not in df.columns]

    if missing:
        raise ValueError(
            "Missing CSV columns: " + ", ".join(missing)
            + ". Please check the first row of scholarships.csv."
        )

    df = df.drop_duplicates()

    df["min_marks"] = pd.to_numeric(df["min_marks"], errors="coerce")
    df["max_income"] = pd.to_numeric(df["max_income"], errors="coerce")
    df["amount"] = pd.to_numeric(df["amount"], errors="coerce")

    df = df.dropna(subset=[
        "scholarship",
        "education",
        "min_marks",
        "max_income"
    ])

    # Restore the column names expected by the other project files
    df.columns = [
        {
            "scholarship": "Scholarship",
            "education": "Education",
            "min_marks": "Min_Marks",
            "max_income": "Max_Income",
            "state": "State",
            "amount": "Amount",
            "description": "Description"
        }.get(col, col)
        for col in df.columns
    ]

    return df
