import ssl
import traceback
from ldap3 import Server, Connection, Tls, ALL, NTLM, SUBTREE
from typing import Optional, Dict, Any, Tuple
from database_pg import ADConfigDatabase
from file_encryption import decrypt_file_content

class LDAPService:
    """Service for authenticating users against AD/LDAP."""
    
    @staticmethod
    def _get_config() -> Optional[Dict[str, Any]]:
        return ADConfigDatabase.get_config()

    @staticmethod
    def _decrypt_password(encrypted_bytes: bytes) -> str:
        if not encrypted_bytes:
            return ""
        decrypted = decrypt_file_content(encrypted_bytes)
        return decrypted.decode('utf-8')

    @staticmethod
    def authenticate(username: str, password: str) -> Tuple[bool, str, Optional[Dict[str, Any]]]:
        """
        Authenticate a user against AD/LDAP.
        
        Args:
            username: The user's username
            password: The user's password
            
        Returns:
            Tuple of (Success (bool), Error/Success Message (str), UserInfo (dict or None))
        """
        config = LDAPService._get_config()
        if not config:
            return False, "AD Configuration not found in database", None

        server_url = config['server_url']
        server_port = config['server_port']
        use_tls = config['use_tls']
        bind_dn = config['bind_dn']
        base_dn = config['base_dn']
        user_filter = config['user_filter']
        
        try:
            bind_password = LDAPService._decrypt_password(config['bind_password_encrypted'])
        except Exception as e:
            print(f"LDAP Error: Failed to decrypt bind password - {e}")
            return False, "Internal error: Failed to retrieve bind password", None

        # Setup TLS if required
        tls_config = None
        if use_tls:
            tls_config = Tls(validate=ssl.CERT_NONE, version=ssl.PROTOCOL_TLSv1_2)

        server = Server(server_url, port=server_port, use_ssl=use_tls, tls=tls_config, get_info=ALL)

        try:
            # Bind with admin service account to search for the user
            # Usually AD uses NTLM if domain is provided (DOMAIN\user), else simple bind
            auth_method = NTLM if '\\' in bind_dn else 'SIMPLE'
            conn = Connection(server, user=bind_dn, password=bind_password, authentication=auth_method, auto_bind=True)
            
            # Format the user filter with the username
            # Ensure the user provided filter has a {username} or %s placeholder
            search_filter = user_filter.replace('{username}', username).replace('%s', username)
            search_filter = search_filter.strip()
            if not search_filter.startswith('('):
                search_filter = f"({search_filter})"
            
            # Search for the user
            conn.search(base_dn, search_filter, search_scope=SUBTREE, attributes=['cn', 'mail', 'sAMAccountName', 'givenName', 'sn', 'memberOf'])
            
            if not conn.entries:
                conn.unbind()
                return False, "Invalid username or password (user not found in directory)", None
                
            user_entry = conn.entries[0]
            user_dn = user_entry.entry_dn
            
            # Attempt to bind with the actual user's credentials to verify their password
            user_conn = Connection(server, user=user_dn, password=password)
            if not user_conn.bind():
                user_conn.unbind()
                conn.unbind()
                return False, "Invalid username or password", None
                
            # Authentication successful, extract user information
            email = str(user_entry.mail) if 'mail' in user_entry and user_entry.mail else f"{username}@domain.local"
            display_name = str(user_entry.cn) if 'cn' in user_entry and user_entry.cn else username
            
            user_info = {
                'username': username,
                'email': email,
                'display_name': display_name,
                'groups': [str(group) for group in user_entry.memberOf] if 'memberOf' in user_entry else []
            }
            
            user_conn.unbind()
            conn.unbind()
            
            return True, "Authentication successful", user_info
            
        except Exception as e:
            print(f"LDAP Authentication Error: {str(e)}")
            traceback.print_exc()
            return False, f"LDAP Connection Error: {str(e)}", None

