from login import PharmaFlowLogin
from ui import PharmaFlowDashboard

def launch_dashboard():
    dashboard = PharmaFlowDashboard()
    dashboard.mainloop()

if __name__ == "__main__":
    login_screen = PharmaFlowLogin(on_login_success=launch_dashboard)
    login_screen.mainloop()
