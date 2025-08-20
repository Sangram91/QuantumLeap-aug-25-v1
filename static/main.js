// QuantumLeap/static/main.js
const ws = new WebSocket(`ws://${location.host}/ws`);
let currentReco = null;

const paperBuyBtn = document.getElementById('paper-buy-btn');
const paperSellBtn = document.getElementById('paper-sell-btn');

ws.onopen = () => console.log("Connection established");
ws.onerror = (error) => console.error("WebSocket Error: ", error);
ws.onmessage = (event) => {
    try {
        const state = JSON.parse(event.data);
        updateUI(state);
    } catch (e) {
        console.error("Failed to parse state", e);
    }
};

function formatCurrency(value) {
    if (typeof value !== 'number') return '--.--';
    return value.toLocaleString('en-IN', { minimumFractionDigits: 2, maximumFractionDigits: 2 });
}

function updateUI(state) {
    document.getElementById('scan-status').textContent = state.scanning_symbol;
    document.getElementById('fyers-status').textContent = state.fyers_connected ? "CONNECTED" : "DISCONNECTED";
    document.getElementById('fyers-status').className = state.fyers_connected ? "text-green" : "text-red";
    
    const recoSignal = document.getElementById('reco-signal');
    const recoSymbol = document.getElementById('reco-symbol');
    const recoPrice = document.getElementById('reco-price');
    currentReco = state.ai_recommendation;

    if (currentReco && currentReco.symbol) {
        recoSignal.textContent = currentReco.signal;
        recoSignal.className = currentReco.signal === 'BUY' ? 'text-green' : 'text-red';
        recoSymbol.textContent = currentReco.symbol;
        recoPrice.textContent = `@ ${formatCurrency(currentReco.price)}`;
        paperBuyBtn.disabled = currentReco.signal !== 'BUY';
        paperSellBtn.disabled = currentReco.signal !== 'SELL';
    } else {
        recoSignal.textContent = "STANDBY";
        recoSignal.className = "text-yellow";
        recoSymbol.textContent = "--";
        recoPrice.textContent = "--.--";
        paperBuyBtn.disabled = true;
        paperSellBtn.disabled = true;
    }

    const portfolio = state.portfolio;
    if (portfolio) {
        document.getElementById('pnl-net-worth').textContent = formatCurrency(portfolio.net_worth);
        document.getElementById('pnl-holdings').textContent = formatCurrency(portfolio.holdings_value);
        document.getElementById('pnl-balance').textContent = formatCurrency(portfolio.balance);
        const totalPnlEl = document.getElementById('pnl-total');
        totalPnlEl.textContent = formatCurrency(portfolio.total_pnl);
        totalPnlEl.className = portfolio.total_pnl >= 0 ? 'text-green' : 'text-red';

        const positionsBody = document.getElementById('positions-body');
        positionsBody.innerHTML = portfolio.positions.map(p => `
            <tr><td>${p.symbol}</td><td>${p.quantity}</td><td>${formatCurrency(p.avg_price)}</td><td>${formatCurrency(p.current_price)}</td><td class="${p.pnl >= 0 ? 'text-green' : 'text-red'}">${formatCurrency(p.pnl)}</td></tr>
        `).join('');

        const tradeHistoryBody = document.getElementById('trade-history-body');
        tradeHistoryBody.innerHTML = portfolio.trades.map(t => `
             <tr><td>${new Date(t.timestamp).toLocaleTimeString()}</td><td>${t.symbol}</td><td class="${t.side === 'BUY' ? 'text-green' : 'text-red'}">${t.side}</td><td>${t.quantity}</td><td>${formatCurrency(t.price)}</td><td>${t.pnl ? formatCurrency(t.pnl) : '--'}</td></tr>
        `).join('');
    }
    
    const logContainer = document.getElementById('log-container');
    logContainer.innerHTML = state.ui_logs.map(log => `<div class="log-entry">> ${log}</div>`).join('');
}

paperBuyBtn.addEventListener('click', () => {
    if (currentReco && currentReco.symbol) {
        fetch('/paper/buy', { method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify({symbol: currentReco.symbol}) });
    }
});
paperSellBtn.addEventListener('click', () => {
     if (currentReco && currentReco.symbol) {
        fetch('/paper/sell', { method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify({symbol: currentReco.symbol}) });
    }
});