#!/bin/bash

# Custom domain setup script for ChatApp
# This script adds a custom domain name to your hosts file

CUSTOM_DOMAIN="ChatApp.focus"
# Auto-detect IP address (gets the first non-localhost IP)
IP_ADDRESS=$(hostname -I | awk '{print $1}')
HOSTS_FILE="/etc/hosts"

echo "📍 Detected IP: $IP_ADDRESS"

echo "🌐 ChatApp Custom Domain Setup"
echo "================================"
echo ""
echo "This will allow you to access your app at: http://${CUSTOM_DOMAIN}:5173"
echo "Instead of: http://${IP_ADDRESS}:5173"
echo ""
echo "⚠️  IMPORTANT: Other devices on your network need to add this to their hosts file too!"
echo ""

# Check if entry already exists
if grep -q "${CUSTOM_DOMAIN}" "${HOSTS_FILE}" 2>/dev/null; then
    echo "✅ Custom domain already configured in ${HOSTS_FILE}"
    echo ""
    grep "${CUSTOM_DOMAIN}" "${HOSTS_FILE}"
    echo ""
    echo "You can now access your app at: http://${CUSTOM_DOMAIN}:5173"
else
    echo "Adding custom domain to ${HOSTS_FILE}..."
    echo "This requires sudo privileges."
    echo ""
    
    # Add entry to hosts file
    echo "${IP_ADDRESS}    ${CUSTOM_DOMAIN}" | sudo tee -a "${HOSTS_FILE}" > /dev/null
    
    if [ $? -eq 0 ]; then
        echo "✅ Successfully added custom domain!"
        echo ""
        echo "Added entry:"
        grep "${CUSTOM_DOMAIN}" "${HOSTS_FILE}"
        echo ""
        echo "🎉 You can now access your app at: http://${CUSTOM_DOMAIN}:5173"
    else
        echo "❌ Failed to add custom domain. Please add manually:"
        echo ""
        echo "Run this command:"
        echo "sudo nano /etc/hosts"
        echo ""
        echo "Then add this line at the end:"
        echo "${IP_ADDRESS}    ${CUSTOM_DOMAIN}"
    fi
fi

echo ""
echo "📝 Next steps:"
echo "1. Restart your Vite dev server (Ctrl+C and run 'npm run dev' again)"
echo "2. Open your browser and go to: http://${CUSTOM_DOMAIN}:5173"
echo ""

