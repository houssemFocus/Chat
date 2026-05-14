# 1. Build & Push images
docker login -u monitoring -p ***REMOVED*** hciacr.azurecr.io

docker build -t hciacr.azurecr.io/chatapp-backend:MVP0.4 ./backend
docker push hciacr.azurecr.io/chatapp-backend:MVP0.4

docker build -t hciacr.azurecr.io/chatapp-frontend:MVP0.4 ./frontend
docker push hciacr.azurecr.io/chatapp-frontend:MVP0.4

docker build -t hciacr.azurecr.io/chatapp-nginx:MVP0.4 ./K8S/nginx
docker push hciacr.azurecr.io/chatapp-nginx:MVP0.4

docker pull qdrant/qdrant:latest
docker tag qdrant/qdrant:latest hciacr.azurecr.io/qdrant:MVP0.4
docker push hciacr.azurecr.io/qdrant:MVP0.4

docker pull postgres:16-alpine
docker tag postgres:16-alpine hciacr.azurecr.io/postgres:MVP0.4
docker push hciacr.azurecr.io/postgres:MVP0.4

# 2. Apply K8s changes & restart
Set-Location K8S
kubectl apply -f backend/deployment.yaml
kubectl apply -f frontend/deployment.yaml
kubectl apply -f nginx/deployment.yaml
kubectl apply -f postgres/statefulset.yaml
kubectl apply -f qdrant/statefulset.yaml

# Or just restart all
kubectl rollout restart deployment/backend deployment/frontend deployment/nginx -n chatapp
Set-Location ..
