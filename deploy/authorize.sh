#!/usr/bin/env bash
# Azure CLI, depuis Cloud Shell Bash ou un poste d'administration connecté.
set -euo pipefail
group=${1:?groupe de ressources}
vm=${2:?nom de la VM source}
account=${3:?compte de stockage}
container=insights-logs-flowlogflowevent
storage=$(az storage account show -g "$group" -n "$account" --query id -o tsv)
scope="$storage/blobServices/default/containers/$container"
role="Storage Blob Data Reader"
# Valider le conteneur et la VM avant tout changement.
az resource show --ids "$scope" --query name -o tsv
id=$(az vm show -g "$group" -n "$vm" --query identity.principalId -o tsv)
if [[ -z "$id" ]]; then
    id=$(az vm identity assign -g "$group" -n "$vm" --query principalId -o tsv)
fi
[[ -n "$id" ]]
count=$(az role assignment list --scope "$scope" --query "[?principalId=='$id' && roleDefinitionName=='$role'] | length(@)" -o tsv)
if [[ "$count" == 0 ]]; then
    az role assignment create --assignee-object-id "$id" --assignee-principal-type ServicePrincipal \
        --role "$role" --scope "$scope" --query roleDefinitionName -o tsv
fi
echo "Lecture du conteneur configurée. Attendre la propagation du rôle."
