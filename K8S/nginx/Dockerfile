# Nginx Docker Image with SSL Certificates
# Certificates are baked into the image for AKS deployment

FROM nginx:alpine

# Create directory for certificates
RUN mkdir -p /etc/nginx/certs

# Copy SSL certificates into the image
# These files must exist in the build context
COPY certs/cert.pem /etc/nginx/certs/tls.crt
COPY certs/key.pem /etc/nginx/certs/tls.key

# Set proper permissions for certificates
RUN chmod 644 /etc/nginx/certs/tls.crt && \
    chmod 600 /etc/nginx/certs/tls.key

# Copy nginx configuration
COPY nginx.conf /etc/nginx/nginx.conf

# Expose HTTP and HTTPS ports
EXPOSE 80 443

# Health check
HEALTHCHECK --interval=30s --timeout=3s --start-period=5s --retries=3 \
    CMD wget --quiet --tries=1 --spider http://localhost/ || exit 1

# Start nginx
CMD ["nginx", "-g", "daemon off;"]

