\version "2.24.0"
% Deck the Halls. Arrangement pour débuter, écrit pour l'appli.
droite = \transpose c c' {
  g4. f8 e4 d | c d e c | d8 e f d e4. d8 | c4 b, c2 | g4. f8 e4 d | c d e c |
  d8 e f d e4. d8 | c4 b, c2 | d4. e8 f4 d | e4. f8 g4 d | e8 fis g4 a8 b c'4 | b a g2 |
  g4. f8 e4 d | c d e c | a8 a a a g4. f8 | e4 d c2 |
}
gauche = {
  c1 | c | g2 c | g, c | c1 | c | g2 c | g, c | g1 | c2 g | c1 | d2 g | c1 | c | f2 c |
  g, c |
}
\score {
  \new PianoStaff <<
    \new Staff = "droite" { \clef treble \key c \major \time 4/4 \droite \bar "|." }
    \new Staff = "gauche" { \clef bass \key c \major \time 4/4 \gauche \bar "|." }
  >>
  \layout { }
}
