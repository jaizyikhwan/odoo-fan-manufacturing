#!/bin/bash
# Simple test runner - run the 5 warranty tests only
set -e

CONTAINER_NAME="odoo-web"
DATABASE="test_db"
ADDONS_PATH="/mnt/extra-addons"

echo "Running 5 warranty tests..."

docker exec -u odoo "$CONTAINER_NAME" odoo -d "$DATABASE" \
    --db_host db --db_port 5432 --db_user odoo --db_password odoo \
    --addons-path "$ADDONS_PATH" \
    --init fan_qc_control,fan_warranty \
    --test-enable --log-level=info --stop-after-init
