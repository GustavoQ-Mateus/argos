#!/usr/bin/env bash
set -euo pipefail

REPO="${1:?Uso: scripts/configurar-repo.sh <dono>/<repositorio> [checks obrigatórios separados por vírgula]}"
WORKFLOWS=".github/workflows"

detectar_checks() {
  local checks=()
  [ -f "$WORKFLOWS/ci-dotnet.yml" ] && checks+=("build-test")
  [ -f "$WORKFLOWS/ci-python.yml" ] && checks+=("lint-test")
  [ -f "$WORKFLOWS/ci-typescript.yml" ] && checks+=("lint-test-build")
  [ -f "$WORKFLOWS/ci-terraform.yml" ] && checks+=("terraform")
  if [ -f "$WORKFLOWS/seguranca.yml" ]; then
    checks+=("segredos" "vulnerabilidades")
    grep -q "^  semgrep:" "$WORKFLOWS/seguranca.yml" && checks+=("semgrep")
  fi
  local joined
  printf -v joined '%s,' "${checks[@]}"
  echo "${joined%,}"
}

CHECKS="${2:-$(detectar_checks)}"
[ -n "$CHECKS" ] || { echo "Nenhum workflow encontrado em $WORKFLOWS. Rode o script na raiz do repositório."; exit 1; }
EXISTENTES=$(gh api "repos/$REPO/branches/main/protection/required_status_checks" -q '.contexts | join(",")' 2>/dev/null || true)
if [ -n "$EXISTENTES" ]; then
  CHECKS=$(printf '%s,%s' "$EXISTENTES" "$CHECKS" | tr ',' '\n' | awk 'NF && !visto[$0]++' | paste -sd, -)
  echo "A main já tinha checks obrigatórios. Eles foram mantidos e somados aos detectados."
fi
echo "Checks obrigatórios: $CHECKS"

echo "Configurando $REPO"

gh api -X PATCH "repos/$REPO" \
  -F delete_branch_on_merge=true \
  -F allow_squash_merge=true \
  -F allow_merge_commit=false \
  -F allow_rebase_merge=false \
  -F squash_merge_commit_title=PR_TITLE \
  -F squash_merge_commit_message=PR_BODY >/dev/null
echo "Merge só por squash e branch apagada depois do merge."

if [ -d .githooks ]; then
  git config core.hooksPath .githooks
  echo "Hooks de git do repositório ligados: pre-commit e pre-push com gitleaks."
fi
if ! command -v gitleaks >/dev/null 2>&1; then
  echo "Atenção: gitleaks não está instalado, e os hooks vão recusar commit e push até instalar."
  echo "Windows: winget install Gitleaks.Gitleaks. Depois reabra o terminal."
fi

SECURITY='{"security_and_analysis":{"secret_scanning":{"status":"enabled"},"secret_scanning_push_protection":{"status":"enabled"}}}'
if echo "$SECURITY" | gh api -X PATCH "repos/$REPO" --input - >/dev/null 2>&1; then
  echo "Varredura de segredos e push protection do GitHub ligadas."
else
  echo "Varredura de segredos do GitHub não disponível neste repositório. Em privado no plano gratuito ela é paga, e valem os hooks e o gitleaks do CI."
fi

gh api -X PUT "repos/$REPO/vulnerability-alerts" >/dev/null && echo "Alertas do Dependabot ligados."
gh api -X PUT "repos/$REPO/automated-security-fixes" >/dev/null && echo "Correções automáticas de segurança ligadas."

CONTEXTS=$(printf '"%s",' ${CHECKS//,/ })
PROTECTION=$(cat <<JSON
{
  "required_status_checks": {"strict": true, "contexts": [${CONTEXTS%,}]},
  "enforce_admins": true,
  "required_pull_request_reviews": {"required_approving_review_count": 0, "dismiss_stale_reviews": true},
  "required_conversation_resolution": true,
  "required_linear_history": true,
  "allow_force_pushes": false,
  "allow_deletions": false,
  "restrictions": null
}
JSON
)

if echo "$PROTECTION" | gh api -X PUT "repos/$REPO/branches/main/protection" --input - >/dev/null 2>&1; then
  echo "main protegida: PR obrigatório, checks obrigatórios, sem force push."
else
  echo "Não deu para proteger a main. Repositório privado em conta ou organização Free não tem proteção de branch."
  echo "Opções: GitHub Pro na conta pessoal, GitHub Team na organização, ou seguir só com os hooks locais e o CI."
fi
