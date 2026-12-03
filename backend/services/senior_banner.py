#Senior Account Deactivation Banner - Jaylen Belle




"""
This file is used to decide if a user should see the banner on their account, The banner is to show that their account will be deactivated in x amount of days.
"""

from datetime import date, datetime

BANNER_WINDOW_DAYS = 30  # Number of days before deactivation to show the banner

try: 

    from services.countdown import days_until_deactivation
except ImportError: #pragma: no cover - only used until anthony's countdown service is merged into the main repo
    def days_until_deactivation(grad_date, today=None):
        """
        Placeholder function for days_until_deactivation. 
        """
        # For demonstration purposes, let's assume the deactivation date is 30 days from today
        today = today or date.today()
        return (grad_date - today).days



def _to_date(value):
    """
    Accepts a date, a datetime, or a string in the format 'YYYY-MM-DD' and returns a date object or none.
    """
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    if isinstance(value, str):
        try:
            return datetime.strptime(value.strip()[:10], "%Y-%m-%d").date()
        except ValueError:
            return None
    return None





def build_message(days_left):
    """
    This is the banner text for the number of days left until the account is deactivated.
    """

    if days_left == 0:
        return "Your account will be deactivated today."
    if days_left == 1:
        return "Your account will be deactivated tomorrow, 1 day Left."
    return f"Your account will be deactivated in {days_left} days."





def get_banner(classification, grad_date, today=None):
    """
    This function returns the banner message if the user is a senior and their account is set to be deactivated in less than 30 days, otherwise none.
    """

    if not isinstance(classification, str) or classification.strip().lower() != "senior":
        return None

    grad = _to_date(grad_date)
    if grad is None:
        return None

    

    today = today or date.today()
    days_left = days_until_deactivation(grad, today=today)
    if days_left is None or days_left < 0 or days_left > BANNER_WINDOW_DAYS:
        return None


    return {"days_left": days_left, "message": build_message(days_left)}




