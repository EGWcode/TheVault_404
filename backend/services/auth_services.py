#By Ryan Grimes 2/27/2026
#Edited by Tykeara Hammond 10/13/2026
#Register user and validate login
from utils.auth_utils import hash_password, verify_password
from config.db import open_db
import re
from datetime import date, datetime
CLASSIFICATIONS = ("freshman", "sophomore", "junior", "senior")

class AuthService:
    def register_user(self, username, password, email, db_conn, classification=None, grad_date=None): #Stores a user's unique ID, username, password, and email into the database
        if not email.strip().lower().endswith("@hamptonu.edu") and not email.strip().lower().endswith("@my.hamptonu.edu"): #Fixed Hampton Login Credentials and added .strip() so a stray space wouldnt fail signup. Added 10/12/2026 by Tykeara Hammond
            print(f"You Must Use a Hampton University Associated Email") 
            return False, "You Must Use a Hampton University Associated Email"
        #password check - Tykeara 
        if not self.validate_password(password):
            print("Password does not meet requirements")
            return False, "Password must be atleast 8 characters and include an uppercase letter, a lowercase letter, a number, and a symbol (#?!@$%^&*_-)"
            #Iteration 5, classification and grad date validation
            if classification is not None or grad_date is not None:
                ok, result = self.validate_class_and_grad_date(classification, grad_date)
                if not ok:
                    return False, result
        hashed_pw = hash_password(password)
        try:
            cur = db_conn.cursor() #Creates a point for data to be entered into database
            query = "INSERT INTO users (username, password, email, classification, grad_date) VALUES (%s, %s, %s, %s, %s)" #Enters data into SQL database. '%s' prevents SQLi by forcing the database to treat user input strictly as data, not as executable SQL code
            cur.execute(query, (username, hashed_pw, email, classification, grad_date)) #Inputs data at cursor point
            db_conn.commit() #Saves changes
            cur.close() #Closes cursor
            return True, "Signup Successful"
        except Exception as e:
            print(f"Registration Error: {e}")
            db_conn.rollback() #If connection fails, all changes are voided to prevent saving partial data
            return False, "Signup Failed"

            
    def validate_class_and_grad_date(self, classification, grad_date):
        classification = (classification or "").strip().lower()
        if classification not in CLASSIFICATIONS:
            return False, "Please select your classification (freshman, sophomore, junior, senior)."
        try:
            grad = datetime.strptime((grad_date or "").strip(), "%Y-%m-%d").date()
        except ValueError:
            return False, "Please enter your expected graduaction date."
        today = date.today()
        if grad < today:
            return False, "Your graduation date can't be in the past."
        if grad.year > today.year + 8:
            return False, "Please enter a real graduation date (within the next 8 years)."
        return True, (classification, grad)


    def validate_password(self, password): #Tykeara Hammond added Password Strength (10/13/2026)
        pattern = r'^(?=.*[a-z])(?=.*[A-Z])(?=.*\d)(?=.*[#?!@$%^&*_-]).{8,}$'
        return bool(re.fullmatch(pattern, password))
    
    def validate_login(self, username, password, db_conn):
        try: 
            cur = db_conn.cursor() #Creates a pointer
            cur.execute("SELECT password, role FROM users WHERE username = %s", (username,)) #Has pointer search for occurence of entered credentials
            result = cur.fetchone() #Fetches the row of data that matches the query
            cur.close() #Closes cursor

            if result and verify_password(result[0], password): #If username and password hash match return true
                return True, result [1]
        
            return False, None
        except Exception as e:
            print(f"Login Error: {e}")
            return False, None
    
    def get_user_cart(self, db_conn, user_id): #Retrieves all items from the persistent database for a specific user.
        try:
            cur = db_conn.cursor()
            cur.execute("""
                SELECT item_id, item_name, price, quantity, size 
                FROM cart_items WHERE user_id = %s
            """, (user_id,))
            rows = cur.fetchall()
            return [{'id': r[0], 'name': r[1], 'price': float(r[2]), 'quantity': r[3], 'size': r[4]} for r in rows]
        except Exception as e:
            print(f"Service Error: Could not fetch cart: {e}")
            return []

    def clear_user_cart(self, db_conn, user_id): #Removes all items from the database bag (useful after checkout).
        try:
            cur = db_conn.cursor()
            cur.execute("DELETE FROM cart_items WHERE user_id = %s", (user_id,))
            db_conn.commit()
        except Exception as e:
            print(f"Service Error: Could not clear cart: {e}")

    # ---------- Account lookups (moved here from auth_controller.py by Nicco Hill 12/2/2026) ----------

    def get_user_id(self, db_conn, username):
        """The users.id for a username, or None if there's no such user."""
        cur = db_conn.cursor()
        cur.execute("SELECT id FROM users WHERE username = %s", (username,))
        row = cur.fetchone()
        cur.close()
        return row[0] if row else None

    def get_user_summary(self, username):
        """{"id", "username", "role"} for the logged-in user's pages, or None."""
        with open_db() as conn:
            cur = conn.cursor()
            cur.execute("SELECT id, username, role FROM users WHERE username = %s", (username,))
            row = cur.fetchone()
        if not row:
            return None
        return {"id": row[0], "username": row[1], "role": row[2]}

    def find_username_by_email(self, email):
        """The username registered to an email (any capitalization), or None."""
        with open_db() as conn:
            cur = conn.cursor()
            cur.execute("SELECT username FROM users WHERE LOWER(email) = LOWER(%s)", (email,))
            row = cur.fetchone()
        return row[0] if row else None
