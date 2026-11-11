(function () {
    script.src = window.SupportPilotConfig?.scriptUrl || "http://localhost:3000/widget.js";
    script.async = true;
    script.onload = function () {
        window.SupportPilot.init({
            tenantId: window.SupportPilotConfig?.tenantId || "default",
            position: window.SupportPilotConfig?.position || "bottom-right",
        });
    };
    document.head.appendChild(script);
})();