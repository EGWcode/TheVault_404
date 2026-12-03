#Senior account deactivation banner controller - Jaylen Belle



"""
This file is used to givve every page that shares the header a senior banner template. 
"""



from flask import session, g

from models import senior_banner as banner_model
from services.senior_banner import get_banner


def current_banner():
    """
    This function return the banner for the logged in user, or none.
    """

    if "_senior_banner" in g:
        return g._senior_banner


    banner = None
    user_id = session.get("user_id")
    if user_id:
        try:
            classification, grad_date = banner_model.get_grad_info(user_id)
            banner = get_banner(classification, grad_date)
        except Exception as e:
            print(f"[senior_banner] {e}")
            banner = None

    
    g._senior_banner = banner
    return banner



def register_senior_banner(app):
    """
    This function registers the senior banner to the app.
    """

    @app.context_processor
    def inject_senior_banner():
        return {"senior_banner": current_banner}