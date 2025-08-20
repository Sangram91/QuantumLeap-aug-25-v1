# QuantumLeap/fyers_api_handler.py
import config
import logging
import webbrowser
from fyers_apiv3 import fyersModel

class FyersAPIHandler:
    def __init__(self, log_ui_func, update_conn_status_func, auth_event, auth_lock, get_auth_code_func):
        self.logger = logging.getLogger(__name__)
        self.log_ui = log_ui_func
        self.update_connection_status = update_conn_status_func
        self.auth_event = auth_event
        self.auth_lock = auth_lock
        self.get_auth_code = get_auth_code_func
        self.fyers = None
        self.log_ui("Fyers handler initialized.")

    def authenticate(self):
        self.log_ui("Starting automated redirect authentication...")
        client_id = config.FYERS_CLIENT_ID; secret_key = config.FYERS_SECRET_KEY; redirect_uri = config.REDIRECT_URI; response_type = "code"; state = "STATE123"
        session = fyersModel.SessionModel(client_id=client_id, secret_key=secret_key, redirect_uri=redirect_uri, response_type=response_type, state=state, grant_type="authorization_code")
        
        try:
            auth_url = session.generate_authcode()
            self.log_ui(f"Opening browser for login...")
            webbrowser.open(auth_url)
            self.log_ui("Waiting for Fyers redirect...")
            was_set = self.auth_event.wait(timeout=120)

            if not was_set: 
                self.log_ui("Authentication timed out."); self.update_connection_status(False); return False
            
            with self.auth_lock: auth_code = self.get_auth_code()
            
            self.log_ui("Processing received auth code...")
            session.set_token(auth_code)
            token_response = session.generate_token()

            if "access_token" in token_response:
                self.log_ui("Access token received. Initializing Fyers client...")
                access_token = token_response["access_token"]
                self.fyers = fyersModel.FyersModel(client_id=client_id, token=access_token, log_path="./logs/")
                self.update_connection_status(True)
                self.log_ui("Fyers connection established.")
                return True
            else:
                self.log_ui(f"Authentication failed: {token_response}"); self.update_connection_status(False); return False
        except Exception as e:
            self.logger.critical("Exception during authentication", exc_info=True)
            self.log_ui(f"An error occurred during authentication: {e}"); self.update_connection_status(False); return False