#!/bin/bash
# ChatApp Kubernetes Deployment Script
# Usage: ./deploy.sh [build|deploy|all|status|delete|logs|restart]

set -e

NAMESPACE="chatapp"
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

# Colors
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
CYAN='\033[0;36m'
NC='\033[0m' # No Color

write_header() {
    echo -e "\n${CYAN}========================================${NC}"
    echo -e "${CYAN} $1${NC}"
    echo -e "${CYAN}========================================${NC}\n"
}

build_images() {
    write_header "Building Docker Images"

    # Build from project root (parent of script dir)
    PROJECT_ROOT="$(dirname "$SCRIPT_DIR")"

    echo -e "${YELLOW}Building backend image...${NC}"
    docker build -t chatapp-backend:latest "$PROJECT_ROOT/backend"

    echo -e "${YELLOW}Building frontend image...${NC}"
    docker build -t chatapp-frontend:latest "$PROJECT_ROOT/frontend"

    # Build nginx with certs
    echo -e "${YELLOW}Building nginx image with SSL certificates...${NC}"
    build_nginx_with_certs

    # Build custom PostgreSQL with init scripts (includes ChatFocusAdmin admin user)
    echo -e "${YELLOW}Building custom PostgreSQL image with init scripts...${NC}"
    docker build -t chatapp-postgres:latest -f "$PROJECT_ROOT/backend/postgres/Dockerfile" "$PROJECT_ROOT/backend/"

    echo -e "${GREEN}Docker images built successfully!${NC}"
}

build_nginx_with_certs() {
    NGINX_DIR="$SCRIPT_DIR/nginx"
    CERTS_DIR="$NGINX_DIR/certs"

    # Verify certs exist
    if [ ! -f "$CERTS_DIR/cert.pem" ] || [ ! -f "$CERTS_DIR/key.pem" ]; then
        echo -e "${RED}SSL certificates not found. Please add cert.pem and key.pem to $CERTS_DIR${NC}"
        exit 1
    fi

    echo -e "${GREEN}Using SSL certificates from $CERTS_DIR${NC}"

    # Build nginx image
    echo -e "${YELLOW}Building chatapp-nginx image...${NC}"
    docker build -t chatapp-nginx:latest "$NGINX_DIR"

    echo -e "${GREEN}Nginx image with SSL certificates built successfully!${NC}"
}

deploy_app() {
    write_header "Deploying to Kubernetes"

    # Create namespace
    echo -e "${YELLOW}Creating namespace...${NC}"
    kubectl apply -f "$SCRIPT_DIR/namespace.yaml"

    # Apply StorageClass
    echo -e "${YELLOW}Applying StorageClass...${NC}"
    kubectl apply -f "$SCRIPT_DIR/storageclass.yaml"

    # Apply secrets and configmaps
    echo -e "${YELLOW}Applying secrets and configmaps...${NC}"
    kubectl apply -f "$SCRIPT_DIR/secrets.yaml"
    kubectl apply -f "$SCRIPT_DIR/configmap.yaml"

    # Deploy PostgreSQL (Init ConfigMap -> PV -> PVC -> StatefulSet -> Service)
    echo -e "${YELLOW}Deploying PostgreSQL...${NC}"
    kubectl apply -f "$SCRIPT_DIR/postgres/init-configmap.yaml"
    kubectl apply -f "$SCRIPT_DIR/postgres/pv.yaml"
    kubectl apply -f "$SCRIPT_DIR/postgres/pvc.yaml"
    kubectl apply -f "$SCRIPT_DIR/postgres/statefulset.yaml"
    kubectl apply -f "$SCRIPT_DIR/postgres/service.yaml"

    # Wait for PostgreSQL
    echo -e "${YELLOW}Waiting for PostgreSQL to be ready...${NC}"
    kubectl wait --for=condition=ready pod -l app=postgres -n $NAMESPACE --timeout=120s

    # Deploy Qdrant (PV -> PVC -> StatefulSet -> Service)
    echo -e "${YELLOW}Deploying Qdrant...${NC}"
    kubectl apply -f "$SCRIPT_DIR/qdrant/pv.yaml"
    kubectl apply -f "$SCRIPT_DIR/qdrant/pvc.yaml"
    kubectl apply -f "$SCRIPT_DIR/qdrant/statefulset.yaml"
    kubectl apply -f "$SCRIPT_DIR/qdrant/service.yaml"

    # Wait for Qdrant
    echo -e "${YELLOW}Waiting for Qdrant to be ready...${NC}"
    kubectl wait --for=condition=ready pod -l app=qdrant -n $NAMESPACE --timeout=120s

    # Deploy Backend (PV -> PVC -> Deployment -> Service)
    echo -e "${YELLOW}Deploying Backend...${NC}"
    kubectl apply -f "$SCRIPT_DIR/backend/pv.yaml"
    kubectl apply -f "$SCRIPT_DIR/backend/pvc.yaml"
    kubectl apply -f "$SCRIPT_DIR/backend/deployment.yaml"
    kubectl apply -f "$SCRIPT_DIR/backend/service.yaml"

    # Deploy Frontend (ConfigMap -> Deployment -> Service)
    echo -e "${YELLOW}Deploying Frontend...${NC}"
    kubectl apply -f "$SCRIPT_DIR/frontend/configmap.yaml"
    kubectl apply -f "$SCRIPT_DIR/frontend/deployment.yaml"
    kubectl apply -f "$SCRIPT_DIR/frontend/service.yaml"

    # Deploy Nginx (uses custom image with certs baked in)
    echo -e "${YELLOW}Deploying Nginx (with SSL certs in Docker image)...${NC}"
    kubectl apply -f "$SCRIPT_DIR/nginx/deployment.yaml"
    kubectl apply -f "$SCRIPT_DIR/nginx/service.yaml"

    # Apply HPA (optional)
    echo -e "${YELLOW}Applying Horizontal Pod Autoscaler...${NC}"
    kubectl apply -f "$SCRIPT_DIR/hpa.yaml"

    echo -e "\n${GREEN}Deployment complete!${NC}"
    get_status
}

get_status() {
    write_header "Deployment Status"
    
    echo -e "${YELLOW}Pods:${NC}"
    kubectl get pods -n $NAMESPACE -o wide
    
    echo -e "\n${YELLOW}Services:${NC}"
    kubectl get services -n $NAMESPACE
    
    echo -e "\n${YELLOW}Persistent Volumes:${NC}"
    kubectl get pv | grep -E "postgres|qdrant|backend" || true
    
    echo -e "\n${YELLOW}Persistent Volume Claims:${NC}"
    kubectl get pvc -n $NAMESPACE
    
    # Get LoadBalancer IP
    NGINX_IP=$(kubectl get svc nginx-service -n $NAMESPACE -o jsonpath='{.status.loadBalancer.ingress[0].ip}' 2>/dev/null || true)
    if [ -n "$NGINX_IP" ]; then
        echo -e "\n${GREEN}Application URL: http://$NGINX_IP${NC}"
    else
        echo -e "\n${YELLOW}Note: LoadBalancer IP pending. For local, use:${NC}"
        echo -e "${YELLOW}  kubectl port-forward svc/nginx-service 8080:80 -n $NAMESPACE${NC}"
    fi
}

delete_app() {
    write_header "Deleting ChatApp from Kubernetes"
    
    read -p "Are you sure you want to delete all ChatApp resources? (yes/no): " confirm
    if [ "$confirm" != "yes" ]; then
        echo -e "${YELLOW}Cancelled.${NC}"
        return
    fi
    
    kubectl delete namespace $NAMESPACE --ignore-not-found
    
    # Delete PVs (they are not namespaced)
    echo -e "${YELLOW}Deleting Persistent Volumes...${NC}"
    kubectl delete pv postgres-pv --ignore-not-found
    kubectl delete pv qdrant-pv --ignore-not-found
    kubectl delete pv backend-user-files-pv --ignore-not-found
    kubectl delete pv backend-generated-files-pv --ignore-not-found
    kubectl delete pv backend-miniverse-pv --ignore-not-found
    kubectl delete pv backend-vector-store-pv --ignore-not-found
    kubectl delete pv backend-saved-responses-pv --ignore-not-found
    
    echo -e "${GREEN}ChatApp deleted.${NC}"
}

get_logs() {
    local component=${1:-backend}
    write_header "Logs for $component"
    kubectl logs -l app=$component -n $NAMESPACE --tail=100 -f
}

restart_component() {
    local component=${1:-backend}
    write_header "Restarting $component"
    kubectl rollout restart deployment/$component -n $NAMESPACE
    kubectl rollout status deployment/$component -n $NAMESPACE
}

show_help() {
    echo "ChatApp Kubernetes Deployment Script"
    echo ""
    echo "Usage: ./deploy.sh [command]"
    echo ""
    echo "Commands:"
    echo "  build    - Build Docker images"
    echo "  deploy   - Deploy to Kubernetes (with PV and PVC)"
    echo "  all      - Build and deploy"
    echo "  status   - Show deployment status"
    echo "  delete   - Delete all resources"
    echo "  logs     - Show backend logs (or: logs <component>)"
    echo "  restart  - Restart backend (or: restart <component>)"
    echo "  help     - Show this help"
    echo ""
}

# Main
ACTION=${1:-all}

case $ACTION in
    build)
        build_images
        ;;
    deploy)
        deploy_app
        ;;
    all)
        build_images
        deploy_app
        ;;
    status)
        get_status
        ;;
    delete)
        delete_app
        ;;
    logs)
        get_logs $2
        ;;
    restart)
        restart_component $2
        ;;
    help|--help|-h)
        show_help
        ;;
    *)
        echo -e "${RED}Unknown command: $ACTION${NC}"
        show_help
        exit 1
        ;;
esac

