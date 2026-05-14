import sys
import os

# Add backend to path
sys.path.append('/home/uid1833@focus.com.tn/Bureau/Chatapp - Focus/backend')

# Set environment variables for testing
os.environ['CHATAPP_DB_HOST'] = '10.5.13.6'
os.environ['CHATAPP_DB_PORT'] = '5432'
os.environ['CHATAPP_DB_NAME'] = 'chatapp'
os.environ['CHATAPP_DB_USER'] = 'chatapp_user'
os.environ['CHATAPP_DB_PASSWORD'] = 'ChatApp2026!Secure'

try:
    from database_pg import SystemSettingsDatabase
    from llm_config import get_llm_frequency_penalty, get_llm_presence_penalty
    
    print("Checking database settings...")
    settings = SystemSettingsDatabase.get_llm_settings()
    print(f"Temperature: {settings.get('temperature')}")
    print(f"Frequency Penalty: {settings.get('frequency_penalty')}")
    print(f"Presence Penalty: {settings.get('presence_penalty')}")
    
    print("\nChecking llm_config helpers...")
    freq = get_llm_frequency_penalty()
    pres = get_llm_presence_penalty()
    print(f"Helper Frequency Penalty: {freq}")
    print(f"Helper Presence Penalty: {pres}")
    
    if freq == 0.1 and pres == 0.1:
        print("\n✅ Verification successful: Default penalties are correctly set.")
    else:
        print("\n❌ Verification failed: Unexpected penalty values.")

except Exception as e:
    print(f"\n❌ Error during verification: {e}")
    import traceback
    traceback.print_exc()
