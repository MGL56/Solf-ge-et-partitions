const fs = require('fs');
const path = require('path');
const vscode = require('vscode');
const { load, grouped } = require('./model');

const STATUS_ICONS = {
  'en-cours': ['sync', 'charts.blue'],
  'a-faire': ['circle-outline', undefined],
  fait: ['pass', 'charts.green'],
  abandonne: ['circle-slash', 'disabledForeground'],
  illisible: ['warning', 'charts.yellow'],
};
const OPEN_GROUPS = ['en-cours', 'a-faire', 'illisible'];

function statusIcon(status) {
  const [name, color] = STATUS_ICONS[status];
  return new vscode.ThemeIcon(name, color && new vscode.ThemeColor(color));
}

function tooltip(ticket) {
  const md = new vscode.MarkdownString();
  md.appendMarkdown('**').appendText(`${ticket.number} ${ticket.titre}`).appendMarkdown('**\n\n');
  md.appendText([ticket.type, ticket.maj && `maj ${ticket.maj}`].filter(Boolean).join(' · '));
  if (ticket.statut === 'en-cours') {
    md.appendMarkdown('\n\n').appendText(`Session : ${ticket.session || '?'}`);
    md.appendMarkdown('\n\n').appendText(`Fichiers : ${ticket.fichiers || 'non précisés'}`);
  }
  if (ticket.description) md.appendMarkdown('\n\n---\n\n').appendText(ticket.description);
  if (ticket.journal.length) {
    md.appendMarkdown('\n\n---\n\n').appendText(ticket.journal[0]);
  }
  return md;
}

class TicketTree {
  constructor(dir) {
    this.dir = dir;
    this.changed = new vscode.EventEmitter();
    this.onDidChangeTreeData = this.changed.event;
    this.reload();
  }

  reload() {
    this.data = load(this.dir);
    this.changed.fire();
  }

  getChildren(node) {
    if (node) return node.children || [];
    const groups = grouped(this.data.tickets).map((group) => ({
      id: group.status, label: group.label, open: OPEN_GROUPS.includes(group.status),
      children: group.tickets.map((ticket) => ({ ticket })),
    }));
    if (this.data.ideas.length) {
      groups.push({ id: 'idees', label: 'Idées', children: this.data.ideas.map((idea) => ({ idea })) });
    }
    return groups;
  }

  getTreeItem(node) {
    const { None, Collapsed, Expanded } = vscode.TreeItemCollapsibleState;
    if (node.ticket) {
      const { ticket } = node;
      const item = new vscode.TreeItem(`${ticket.number} ${ticket.titre}`, None);
      item.id = ticket.file;
      item.description = [ticket.type, ticket.statut !== 'a-faire' && ticket.maj].filter(Boolean).join(' · ');
      item.iconPath = statusIcon(ticket.statut);
      item.tooltip = tooltip(ticket);
      item.contextValue = 'ticket';
      item.command = { command: 'tickets.open', title: 'Ouvrir', arguments: [ticket.file] };
      return item;
    }
    if (node.idea) {
      const item = new vscode.TreeItem(node.idea, None);
      item.iconPath = new vscode.ThemeIcon('lightbulb');
      item.tooltip = node.idea;
      return item;
    }
    const item = new vscode.TreeItem(node.label, node.open ? Expanded : Collapsed);
    item.id = node.id;
    item.description = String(node.children.length);
    return item;
  }
}

function openPreview(file) {
  return vscode.commands.executeCommand('markdown.showPreview', vscode.Uri.file(file));
}

async function search(tree) {
  const items = grouped(tree.data.tickets).flatMap((group) => [
    { label: group.label, kind: vscode.QuickPickItemKind.Separator },
    ...group.tickets.map((ticket) => ({
      label: `${ticket.number} ${ticket.titre}`, description: ticket.type,
      detail: ticket.description.replace(/\s+/g, ' '), iconPath: statusIcon(ticket.statut), file: ticket.file,
    })),
  ]);
  const picked = await vscode.window.showQuickPick(items, {
    placeHolder: 'Numéro, titre, type ou description', matchOnDescription: true, matchOnDetail: true,
  });
  if (picked) await openPreview(picked.file);
}

function activate(context) {
  const root = (vscode.workspace.workspaceFolders || []).map((f) => f.uri.fsPath)
    .find((dir) => fs.existsSync(path.join(dir, 'tools', 'ticket.py')));
  if (!root) return undefined;

  const dir = path.join(root, 'tickets');
  const tree = new TicketTree(dir);
  const view = vscode.window.createTreeView('tickets.list', { treeDataProvider: tree });
  const refresh = () => {
    tree.reload();
    const count = tree.data.tickets.filter((t) => t.statut === 'en-cours').length;
    view.badge = count ? { value: count, tooltip: `${count} ticket(s) en cours` } : undefined;
  };
  // ticket.py peut écrire plusieurs fichiers d'affilée : un seul rechargement.
  let timer;
  const later = () => { clearTimeout(timer); timer = setTimeout(refresh, 150); };
  const watcher = vscode.workspace.createFileSystemWatcher(new vscode.RelativePattern(dir, '*.md'));

  context.subscriptions.push(
    view, watcher, { dispose: () => clearTimeout(timer) },
    watcher.onDidCreate(later), watcher.onDidChange(later), watcher.onDidDelete(later),
    vscode.commands.registerCommand('tickets.refresh', refresh),
    vscode.commands.registerCommand('tickets.search', () => search(tree)),
    vscode.commands.registerCommand('tickets.open', openPreview),
    vscode.commands.registerCommand('tickets.openSource', (node) => vscode.window.showTextDocument(vscode.Uri.file(node.ticket.file))),
  );
  refresh();
  vscode.commands.executeCommand('setContext', 'tickets.available', true);
  return { tree, view }; // pour les tests
}

module.exports = { activate };
