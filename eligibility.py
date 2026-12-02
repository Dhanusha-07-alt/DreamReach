
def check_eligibility(student, scholarship):

    if student["education"] != scholarship["Education"]:
        return False

    if student["percentage"] < scholarship["Min_Marks"]:
        return False

    if student["income"] > scholarship["Max_Income"]:
        return False

    if scholarship["State"] not in ["All India", student["state"]]:
        return False

    return True
