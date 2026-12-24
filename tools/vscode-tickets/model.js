// Lecture du dossier tickets/, sans dépendance à VS Code. Format défini par tools/ticket.py.
const fs = require('fs');
const path = require('path');

const GROUPS = [
  { status: 'en-cours', label: 'En cours' },
  { status: 'a-faire', label: 'À faire' },
  { status: 'fait', label: 'Faits' },
  { status: 'abandonne', label: 'Abandonnés' },
  { status: 'illisible', label: 'Illisibles' },
];

function parseTicket(file, text) {
  const ticket = {
    file, number: path.basename(file).slice(0, 3), titre: path.basename(file, '.md'),
    type: '', statut: 'illisible', session: '', fichiers: '', maj: '', description: '', journal: [],
  };
  const match = /^---\n([\s\S]*?)\n---\n([\s\S]*)$/.exec(text.replace(/\r\n/g, '\n'));
  if (!match) return ticket;
  for (const line of match[1].split('\n')) {
    const colon = line.indexOf(':');
    const key = line.slice(0, colon).trim();
    if (['titre', 'type', 'statut', 'session', 'fichiers', 'maj'].includes(key)) {
      ticket[key] = line.slice(colon + 1).trim();
    }
  }
  if (!GROUPS.some((g) => g.status === ticket.statut)) ticket.statut = 'illisible';
  const [before, journal = ''] = match[2].split(/^## Journal[ \t]*$/m);
  ticket.description = before
    .replace(/^\s*# \d{3} · .*\n(\s*\*\*.*\*\* · .*\n)?/, '').replace(/^## Description[ \t]*$/m, '').trim();
  ticket.journal = journal.split(/^### /m).slice(1).map((entry) => entry.trim()); // la plus récente d'abord
  return ticket;
}

function parseIdeas(text) {
  return text.split(/\r?\n/).filter((l) => l.startsWith('- ')).map((l) => l.slice(2));
}

function load(dir) {
  const names = fs.existsSync(dir) ? fs.readdirSync(dir).sort() : [];
  const tickets = [];
  for (const name of names.filter((n) => /^\d{3}-.*\.md$/.test(n))) {
    const file = path.join(dir, name);
    try {
      tickets.push(parseTicket(file, fs.readFileSync(file, 'utf8')));
    } catch (error) {
      if (error.code !== 'ENOENT') throw error; // supprimé entre-temps
    }
  }
  const ideas = names.includes('IDEES.md') ? parseIdeas(fs.readFileSync(path.join(dir, 'IDEES.md'), 'utf8')) : [];
  return { tickets, ideas };
}

// Groupes non vides ; à faire par numéro, les autres du plus récent au plus ancien.
function grouped(tickets) {
  return GROUPS.map((group) => ({
    ...group,
    tickets: tickets.filter((t) => t.statut === group.status).sort((a, b) =>
      (group.status === 'a-faire' ? 0 : b.maj.localeCompare(a.maj)) || a.number.localeCompare(b.number)),
  })).filter((g) => g.tickets.length);
}

module.exports = { parseTicket, parseIdeas, load, grouped };
