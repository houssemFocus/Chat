# Custom PostgreSQL image with init scripts for ChatApp
# This ensures the ChatFocusAdmin admin user is created on first database initialization

FROM postgres:16-alpine

# Copy init scripts to the docker-entrypoint-initdb.d directory
# These scripts run automatically when the database is first created
COPY db_init/*.sql /docker-entrypoint-initdb.d/

# Set proper permissions
RUN chmod 644 /docker-entrypoint-initdb.d/*.sql

# Labels
LABEL maintainer="ChatFocus Team"
LABEL description="PostgreSQL with ChatApp schema and admin user initialization"
LABEL version="1.0"

