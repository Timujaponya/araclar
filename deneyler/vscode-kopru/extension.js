// Araçlar VS Code köprü eklentisi (C100)
const fs = require('fs');
const path = require('path');
const os = require('os');
const http = require('http');

function pencereBilgisi() {
  const yol = path.join(os.homedir(), '.config', 'araclar', 'pencere.json');
  return JSON.parse(fs.readFileSync(yol, 'utf8'));
}

function islemGonder(islem, veri) {
  const { port, anahtar } = pencereBilgisi();
  const govde = JSON.stringify({ islem, veri });
  return new Promise((resolve, reject) => {
    const req = http.request({
      hostname: '127.0.0.1', port, path: '/islem', method: 'POST',
      headers: { 'Content-Type': 'application/json', 'X-Anahtar': anahtar, 'Content-Length': Buffer.byteLength(govde) }
    }, res => {
      let buf = '';
      res.on('data', d => buf += d);
      res.on('end', () => resolve(JSON.parse(buf)));
    });
    req.on('error', reject);
    req.write(govde);
    req.end();
  });
}

function activate(context) {
  const vscode = require('vscode');
  context.subscriptions.push(vscode.commands.registerCommand('araclar.sohbetAc', async () => {
    const editor = vscode.window.activeTextEditor;
    if (!editor) return vscode.window.showInformationMessage('Açık dosya yok.');
    const dosya = editor.document.uri.fsPath;
    try {
      await islemGonder('liste', {});
      vscode.window.showInformationMessage(`Araçlar bağlantısı hazır: ${path.basename(dosya)}`);
    } catch (e) {
      vscode.window.showErrorMessage(`Araçlar sunucusu açık değil: ${e.message}`);
    }
  }));
}

module.exports = { activate, pencereBilgisi, islemGonder };
