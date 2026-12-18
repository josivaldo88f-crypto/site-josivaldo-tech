/* Fachada do vídeo: o iframe do YouTube só entra depois do clique.
   Antes disso o navegador não fala com o YouTube e nenhum cookie é criado. */
(function () {
  "use strict";
  document.addEventListener("click", function (ev) {
    var botao = ev.target.closest ? ev.target.closest(".video__abrir") : null;
    if (!botao) return;
    var figura = botao.closest(".video");
    var id = figura && figura.getAttribute("data-video");
    if (!id) return;

    var iframe = document.createElement("iframe");
    iframe.src = "https://www.youtube-nocookie.com/embed/" + encodeURIComponent(id) +
                 "?autoplay=1&rel=0&modestbranding=1";
    iframe.title = botao.querySelector(".video__rotulo")
      ? botao.querySelector(".video__rotulo").textContent
      : "Vídeo do YouTube";
    iframe.setAttribute("allow",
      "accelerometer; autoplay; clipboard-write; encrypted-media; gyroscope; picture-in-picture");
    iframe.setAttribute("allowfullscreen", "");
    iframe.setAttribute("referrerpolicy", "strict-origin-when-cross-origin");
    iframe.setAttribute("loading", "lazy");

    botao.replaceWith(iframe);
    // o aviso "clique para carregar" não serve mais depois do clique
    var legenda = figura.querySelector("figcaption");
    if (legenda) legenda.remove();
    iframe.focus();
  });
})();
