# ── K3S / Kubernetes ─────────────────────────────────────────────────
if [[ -z ${KUBECONFIG:-} && -f "$HOME/.config/k3s/k3s.yaml" ]]; then
    export KUBECONFIG="$HOME/.config/k3s/k3s.yaml"
fi
[[ ! -o interactive ]] || alias k="kubectl"

if [[ -o interactive && ( ${TERM_PROGRAM:-} == rex || -n ${REX_BLOCK:-} ) && -x "$HOME/.local/bin/ropen" ]]; then
    alias open=ropen
fi
