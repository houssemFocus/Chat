# 🌐 Custom Domain Setup for ChatApp

Access your ChatApp with a friendly domain name instead of an IP address - **from any device on your local network!**

## 🎯 What This Does

**Before:** `http://<YOUR_IP>:5173`
**After:** `http://ChatApp.focus:5173`

> **Find your IP:** Run `hostname -I` on Linux/Mac to get your network IP.

Works on **ALL devices** on your local network (phones, tablets, other computers)!

## 🚀 Quick Setup - Server (Your Computer)

Run the setup script on the computer running the ChatApp server:

```bash
./setup_custom_domain.sh
```

This will:
1. Add `ChatApp.focus` to your `/etc/hosts` file
2. Auto-detect and map it to your network IP

## 📝 Manual Setup - Server (If Automatic Fails)

If the script doesn't work, add the domain manually on your server computer:

1. **Edit the hosts file:**
   ```bash
   sudo nano /etc/hosts
   ```

2. **Add this line at the end:** (replace `<YOUR_IP>` with your actual IP from `hostname -I`)
   ```
   <YOUR_IP>    ChatApp.focus
   ```

3. **Save and exit:**
   - Press `Ctrl + O` to save
   - Press `Enter` to confirm
   - Press `Ctrl + X` to exit

## 📱 Setup for Other Devices on Your Network

To access `http://ChatApp.focus:5173` from **other devices** (phones, tablets, other computers), each device needs to know where `ChatApp.focus` points to.

### For Linux/Mac Devices:

1. **Edit hosts file:**
   ```bash
   sudo nano /etc/hosts
   ```

2. **Add this line:** (use the server's IP address)
   ```
   <SERVER_IP>    ChatApp.focus
   ```

3. **Save and exit** (Ctrl+O, Enter, Ctrl+X)

### For Windows Devices:

1. **Open Notepad as Administrator:**
   - Search for "Notepad"
   - Right-click → "Run as administrator"

2. **Open hosts file:**
   - File → Open
   - Navigate to: `C:\Windows\System32\drivers\etc\hosts`
   - Change file type to "All Files" to see it

3. **Add this line at the end:** (use the server's IP address)
   ```
   <SERVER_IP>    ChatApp.focus
   ```

4. **Save the file**

### For Android Devices:

**Option 1: Using a Hosts Editor App (Requires Root)**
1. Install "Hosts Editor" from Play Store
2. Add entry: `<SERVER_IP>    ChatApp.focus`

**Option 2: Without Root - Use IP Address**
- Just use `http://<SERVER_IP>:5173` on Android devices

### For iOS Devices (iPhone/iPad):

**Without Jailbreak - Use IP Address**
- Just use `http://<SERVER_IP>:5173` on iOS devices

**Note:** For mobile devices, it's often easier to just use the IP address unless you have root/jailbreak access.

## 🔄 Restart Your Dev Server

After adding the custom domain:

1. **Stop the current dev server** (if running):
   - Press `Ctrl + C` in the terminal running `npm run dev`

2. **Start it again:**
   ```bash
   cd frontend
   npm run dev
   ```

## 🌟 Access Your App

Open your browser and go to:
```
http://ChatAppFocus.local:5173
```

## ✅ What Was Changed

### 1. Vite Configuration (`frontend/vite.config.ts`)
Configured to accept connections from any device on the network:
```typescript
server: {
  host: '0.0.0.0',        // Listen on all network interfaces
  port: 5173,
  strictPort: false,      // Allow any hostname
  // ... rest of config
}
```

### 2. System Hosts File (`/etc/hosts`)
Added domain mapping on each device:
```
<YOUR_IP>    ChatApp.focus
```

## 🎨 Want a Different Domain Name?

You can use any name you want! Just update the hosts file on each device:

```
<YOUR_IP>    YourCustomName.anything
```

Examples:
- `ChatApp.focus`
- `MyApp.dev`
- `LocalChat.app`
- `anything.you.want`

The Vite server is configured to accept any hostname, so you only need to update the hosts files!

## 🔍 Troubleshooting

### Domain doesn't work?

1. **Check hosts file on the device:**
   ```bash
   cat /etc/hosts | grep ChatApp
   ```
   Should show: `<YOUR_IP>    ChatApp.focus`

2. **Restart dev server:**
   Make sure you restarted Vite after making changes

3. **Clear browser cache:**
   - Press `Ctrl + Shift + R` to hard refresh

4. **Check IP address:**
   Verify your current network IP:
   ```bash
   hostname -I
   ```

5. **Check firewall:**
   Make sure port 5173 is open:
   ```bash
   sudo ufw allow 5173
   ```

### Still using IP address?

Make sure you're typing the full URL with `http://`:
```
http://ChatApp.focus:5173
```

### Can't access from other devices?

1. **Check if server is accessible via IP first:**
   - Try `http://<SERVER_IP>:5173` from the other device
   - If this doesn't work, it's a network/firewall issue, not a domain issue

2. **Make sure you added the hosts entry on the OTHER device:**
   - Each device needs its own hosts file entry
   - The server's hosts file only affects the server

3. **Check if devices are on the same network:**
   - All devices must be on the same local network
   - Check WiFi/Ethernet connection

## 🎉 Enjoy Your Custom Domain!

Now you can share a friendly URL with others on your network:
- **Before:** "Go to http://<YOUR_IP>:5173"
- **After:** "Go to http://ChatApp.focus:5173"

Much easier to remember! 😄

## 📋 Quick Reference

### On Your Server Computer:
```bash
# Get your IP first
MY_IP=$(hostname -I | awk '{print $1}')
echo "Your IP is: $MY_IP"

# Add to /etc/hosts
echo "$MY_IP    ChatApp.focus" | sudo tee -a /etc/hosts

# Restart dev server
cd frontend
npm run dev
```

### On Other Linux/Mac Computers:
```bash
# Add to /etc/hosts (use server's IP)
echo "<SERVER_IP>    ChatApp.focus" | sudo tee -a /etc/hosts
```

### On Windows Computers:
1. Run Notepad as Administrator
2. Open `C:\Windows\System32\drivers\etc\hosts`
3. Add: `<SERVER_IP>    ChatApp.focus`
4. Save

### On Mobile Devices:
- **Easiest:** Just use `http://<SERVER_IP>:5173`
- **Advanced:** Use a hosts editor app (requires root/jailbreak)

### Access the App:
```
http://ChatApp.focus:5173
```

Works from **any device** on your local network! 🚀

