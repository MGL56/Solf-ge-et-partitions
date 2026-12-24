const test = require('node:test');
const assert = require('node:assert');
const { parseTicket, parseIdeas, grouped } = require('../model');

const text = (statut, maj = '2026-12-22 14:00') =>
  `---\ntitre: Rythme : lecture\ntype: evolution\nstatut: ${statut}\nsession:\nfichiers: a.py b.py\nmaj: ${maj}\n---\n
# 002 · Rythme : lecture\n\n**À faire** · évolution · mis à jour le ${maj}\n
## Description\n\nUn texte.\n\n## Journal\n\n### 2026-12-22 14:00 · Fait\n\nRésumé.\n\n- détail\n\n### 2026-12-22 13:00 · Note\n\nAvant.\n`;

test('lit en-tête, description et journal', () => {
  const t = parseTicket('/x/002-rythme.md', text('a-faire'));
  assert.equal(t.number, '002');
  assert.equal(t.titre, 'Rythme : lecture');
  assert.equal(t.session, '');
  assert.equal(t.description, 'Un texte.');
  assert.deepEqual(t.journal, ['2026-12-22 14:00 · Fait\n\nRésumé.\n\n- détail', '2026-12-22 13:00 · Note\n\nAvant.']);
});

test('un fichier abîmé ou un statut inconnu reste visible', () => {
  assert.equal(parseTicket('/x/003-a.md', 'rien').statut, 'illisible');
  assert.equal(parseTicket('/x/003-a.md', text('bidon')).statut, 'illisible');
});

test('groupe par statut, faits les plus récents en premier', () => {
  const groups = grouped([
    parseTicket('/x/001-a.md', text('fait', '2026-12-20 10:00')),
    parseTicket('/x/002-b.md', text('fait', '2026-12-21 10:00')),
    parseTicket('/x/004-d.md', text('a-faire', '2026-12-22 10:00')),
    parseTicket('/x/003-c.md', text('a-faire')),
  ]);
  assert.deepEqual(groups.map((g) => [g.status, g.tickets.map((t) => t.number)]),
    [['a-faire', ['003', '004']], ['fait', ['002', '001']]]);
});

test('idées', () => assert.deepEqual(parseIdeas('# Titre\n\n- une\n- deux\n'), ['une', 'deux']));
