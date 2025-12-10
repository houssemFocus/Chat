#!/bin/bash

# Quick setup for ChatApp.focus domain
# Run this on your server computer

DOMAIN="ChatApp.focus"
# Auto-detect IP address (gets the first non-localhost IP)
IP=$(hostname -I | awk '{print $1}')

echo "🚀 Setting up ChatApp.focus..."
echo "📍 Detected IP: $IP"
echo ""

# Add to hosts file
if grep -q "$DOMAIN" /etc/hosts 2>/dev/null; then
    echo "✅ $DOMAIN already in /etc/hosts"
else
    echo "Adding $DOMAIN to /etc/hosts..."
    echo "$IP    $DOMAIN" | sudo tee -a /etc/hosts > /dev/null
    echo "✅ Added $DOMAIN to /etc/hosts"
fi

echo ""
echo "🎉 Setup complete!"
echo ""
echo "📝 Next steps:"
echo "1. Restart your dev server:"
echo "   cd frontend"
echo "   npm run dev"
echo ""
echo "2. Access your app at: http://$DOMAIN:5173"
echo ""
echo "📱 For other devices on your network:"
echo "   Add this line to their /etc/hosts file:"
echo "   $IP    $DOMAIN"
echo ""
echo "   See CUSTOM_DOMAIN_SETUP.md for detailed instructions"
echo ""

