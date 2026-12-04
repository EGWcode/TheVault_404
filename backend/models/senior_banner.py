#Senior Account Deactivation Banner model - Jaylen Belle




"""
This file is used to read the classification and grad_date of a user to determine if they should see the banner on their account, The banner is to show that their account will be deactivated in x amount of days.
"""




from db import get_connection



def get_grad_info(user_id):
    """
    This function returns the classification and grad_date of a user from the database or none if not found.
    """

    conn = get_connection()
    if conn is None:
        return None, None
    try:
        cur = conn.cursor()
        cur.execute("SELECT classification, grad_date FROM users WHERE id = %s", (user_id,))
        row = cur.fetchone()
        cur.close()
        return (row[0], row[1]) if row else (None, None)
    except Exception as e:
        #if colums arent there, it doesn't break the page
        print(f"[senior_banner] could not read the grad info for user {user_id}: {e}")
        return None, None

        
    finally:
        conn.close()