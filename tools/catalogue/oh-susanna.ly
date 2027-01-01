\version "2.24.0"
% Oh! Susanna. Arrangement pour débuter, écrit pour l'appli.
droite = \transpose c c' {
  c8 d | e4 g g4. a8 | g4 e c4. d8 | e4 e d c | d2. c8 d | e4 g g4. a8 | g4 e c4. d8 |
  e4 e d d | c1 | f2 f | a4 a2 a4 | g g e c | d2. c8 d | e4 g g4. a8 | g4 e c d |
  e e d d | c2. |
}
gauche = {
  r4 | c1 | c | c | g | c | c | c2 g | c1 | f | f | c | g | c | c | c2 g | c2. |
}
\score {
  \new PianoStaff <<
    \new Staff = "droite" { \clef treble \key c \major \time 4/4 \partial 4 \droite \bar "|." }
    \new Staff = "gauche" { \clef bass \key c \major \time 4/4 \partial 4 \gauche \bar "|." }
  >>
  \layout { }
}
