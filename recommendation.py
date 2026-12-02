
from eligibility import check_eligibility

def recommend_scholarships(student, scholarships):

    results = []

    for _, scholarship in scholarships.iterrows():

        if check_eligibility(student, scholarship):
            results.append(scholarship.to_dict())

    return results
