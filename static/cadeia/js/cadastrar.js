// Preview do valor a cobrar no formulário de cadastro.
// TABELA é injetada pelo template (cadastrar.html).
(function () {
  "use strict";

  const tabela = (typeof TABELA !== "undefined") ? TABELA : [];
  const selectTempo = document.querySelector("[name='tempo_minutos']");
  const valorDisplay = document.getElementById("valor-display");

  function fmt(v) {
    return "R$ " + Number(v).toFixed(2).replace(".", ",");
  }

  function atualizar() {
    if (!selectTempo || !valorDisplay) return;
    const min = parseInt(selectTempo.value, 10) || 0;
    const item = tabela.find((t) => t.min === min);
    valorDisplay.textContent = item ? fmt(item.valor) : fmt(0);
  }

  if (selectTempo) {
    selectTempo.addEventListener("change", atualizar);
    // Recalcula preview também quando o valor vier preenchido (erro de form).
    atualizar();
  }
})();