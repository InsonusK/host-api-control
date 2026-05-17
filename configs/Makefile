# Infrastructure Makefile
# This Makefile is executed by the MakeRunner via subprocess argument arrays.
# NEVER use shell metacharacters in target names or variable values.

.PHONY: start-vm stop-vm restart-vm create-snapshot reload-client vpn-status compose-up compose-down build-image

# VM Control targets
start-vm:
	@echo "Starting VM: $(vm_name)"
	@sleep 1
	@echo "VM $(vm_name) started successfully"

stop-vm:
	@echo "Stopping VM: $(vm_name)"
	@sleep 1
	@echo "VM $(vm_name) stopped successfully"

restart-vm:
	@echo "Restarting VM: $(vm_name)"
	@sleep 2
	@echo "VM $(vm_name) restarted successfully"

create-snapshot:
	@echo "Creating snapshot for VM: $(vm_name)"
	@sleep 3
	@echo "Snapshot created for $(vm_name)"

# VPN Control targets
reload-client:
	@echo "Reloading VPN client: $(client)"
	@sleep 1
	@echo "VPN client $(client) reloaded"

vpn-status:
	@echo "VPN status for $(client):"
	@echo "  Status: connected"
	@echo "  Uptime: 42h 15m"

# Docker Control targets
compose-up:
	@echo "Running docker-compose up for project: $(project)"
	@sleep 2
	@echo "Project $(project) is up"

compose-down:
	@echo "Running docker-compose down for project: $(project)"
	@sleep 2
	@echo "Project $(project) is down"

build-image:
	@echo "Building Docker image for service: $(service)"
	@sleep 3
	@echo "Image for $(service) built successfully"
