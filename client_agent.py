import psutil
import time
import requests
import platform
import uuid
import json
from datetime import datetime
import os

# Configuration
SERVER_URL = "http://localhost:5000/api"  # CHANGE THIS!
CHECK_INTERVAL = 30  # seconds
IDLE_TIMEOUT = 300  # 5 minutes

class ActivityTracker:
    def __init__(self):
        self.pc_identifier = self.get_pc_identifier()
        self.employee_id = None
        self.is_running = False
        self.active_time = 0
        self.idle_time = 0
        self.last_activity = time.time()
        self.current_app = None
        
    def get_pc_identifier(self):
        """Get unique PC identifier"""
        mac = ':'.join(['{:02x}'.format((uuid.getnode() >> i) & 0xff) 
                        for i in range(0, 48, 8)])
        return f"{platform.node()}_{mac}"
    
    def show_consent_dialog(self):
        """Show monitoring consent dialog"""
        print("=" * 60)
        print("EMPLOYEE MONITORING NOTICE")
        print("=" * 60)
        print("\nThis software will track your work activities during work hours:")
        print("- Applications used")
        print("- Websites visited")
        print("- Active/idle time")
        print("\nTracking occurs ONLY:")
        print("- During work hours (9 AM - 5 PM)")
        print("- On company devices")
        print("- With your knowledge and consent")
        print("\nYou can view your own tracking data at any time.")
        print("=" * 60)
        
        consent = input("\nDo you consent to activity monitoring? (yes/no): ")
        return consent.lower() in ['yes', 'y']
    
    def register_with_server(self):
        """Register this PC with the server"""
        # Get employee ID (in production, from AD or login)
        employee_id = input("Enter your Employee ID: ")
        
        consent = self.show_consent_dialog()
        
        if not consent:
            print("❌ Consent denied. Exiting.")
            return False
        
        try:
            response = requests.post(f"{SERVER_URL}/agent/register", json={
                'employee_id': employee_id,
                'pc_identifier': self.pc_identifier,
                'consent': consent,
                'hostname': platform.node(),
                'os': platform.system()
            }, timeout=10)
            
            if response.status_code == 200:
                data = response.json()
                self.employee_id = data.get('employee_id')
                print(f"✅ Registration successful! Employee ID: {self.employee_id}")
                return True
            else:
                print(f"❌ Registration failed: {response.text}")
                return False
            
        except Exception as e:
            print(f"❌ Registration error: {e}")
            return False
    
    def get_active_window(self):
        """Get currently active window/application"""
        try:
            if platform.system() == 'Windows':
                import win32gui
                import win32process
                
                hwnd = win32gui.GetForegroundWindow()
                _, pid = win32process.GetWindowThreadProcessId(hwnd)
                
                process = psutil.Process(pid)
                app_name = process.name()
                window_title = win32gui.GetWindowText(hwnd)
                
                return app_name, window_title
                
            # Add Linux/Mac implementations here
            
        except Exception as e:
            return None, None
    
    def categorize_app(self, app_name):
        """Categorize application as productive/neutral/unproductive"""
        app_lower = app_name.lower() if app_name else ''
        
        productive = ['code', 'visual studio', 'pycharm', 'excel', 'word']
        unproductive = ['facebook', 'twitter', 'youtube', 'netflix']
        
        for keyword in productive:
            if keyword in app_lower:
                return 'productive'
        
        for keyword in unproductive:
            if keyword in app_lower:
                return 'unproductive'
        
        return 'neutral'
    
    def check_idle_time(self):
        """Check if user is idle"""
        try:
            if platform.system() == 'Windows':
                import ctypes
                class LASTINPUTINFO(ctypes.Structure):
                    _fields_ = [('cbSize', ctypes.c_uint), ('dwTime', ctypes.c_ulong)]
                
                lastInputInfo = LASTINPUTINFO()
                lastInputInfo.cbSize = ctypes.sizeof(lastInputInfo)
                ctypes.windll.user32.GetLastInputInfo(ctypes.byref(lastInputInfo))
                
                millis = ctypes.windll.kernel32.GetTickCount() - lastInputInfo.dwTime
                return millis / 1000.0
            
            return 0
            
        except:
            return 0
    
    def send_heartbeat(self):
        """Send activity data to server"""
        idle_seconds = self.check_idle_time()
        status = 'idle' if idle_seconds > IDLE_TIMEOUT else 'active'
        
        app_name, window_title = self.get_active_window()
        app_category = self.categorize_app(app_name) if app_name else 'unknown'
        
        # Calculate time
        if status == 'active':
            self.active_time += CHECK_INTERVAL / 3600  # Convert to hours
        else:
            self.idle_time += CHECK_INTERVAL / 3600
        
        productivity = self.calculate_productivity()
        
        try:
            response = requests.post(f"{SERVER_URL}/agent/heartbeat", json={
                'pc_identifier': self.pc_identifier,
                'status': status,
                'current_app': app_name,
                'window_title': window_title,
                'app_category': app_category,
                'active_time': self.active_time,
                'idle_time': self.idle_time,
                'productivity_score': productivity,
                'duration': CHECK_INTERVAL
            }, timeout=10)
            
            if response.status_code == 200:
                print(f"✓ Heartbeat sent | Status: {status} | App: {app_name}")
                return True
            else:
                print(f"✗ Heartbeat failed: {response.status_code}")
                return False
            
        except Exception as e:
            print(f"✗ Heartbeat error: {e}")
            return False
    
    def calculate_productivity(self):
        """Calculate productivity score"""
        total_time = self.active_time + self.idle_time
        if total_time == 0:
            return 0
        
        active_percent = (self.active_time / total_time) * 100
        return min(100, active_percent * 0.9)  # Cap at 100%
    
    def run(self):
        """Main tracking loop"""
        print("\n" + "=" * 60)
        print("EMPLOYEE ACTIVITY TRACKER - CLIENT AGENT")
        print("=" * 60)
        
        if not self.register_with_server():
            return
        
        print(f"\n🟢 Tracking started...")
        print(f"PC Identifier: {self.pc_identifier}")
        print(f"Check Interval: {CHECK_INTERVAL} seconds")
        print(f"Press Ctrl+C to stop\n")
        
        self.is_running = True
        
        try:
            while self.is_running:
                self.send_heartbeat()
                time.sleep(CHECK_INTERVAL)
        except KeyboardInterrupt:
            print("\n\n⏹️  Tracking stopped by user")
            self.is_running = False

if __name__ == '__main__':
    tracker = ActivityTracker()
    tracker.run()