\version "2.24.0"
% Vive le vent (Jingle Bells). Arrangement pour débuter, écrit pour l'appli.
droite = \transpose c c' {
  e4 e e2 | e4 e e2 | e4 g c4. d8 | e1 | f4 f f4. f8 | f4 e e e8 e | e4 d d e | d2 g |
  e4 e e2 | e4 e e2 | e4 g c4. d8 | e1 | f4 f f4. f8 | f4 e e e8 e | g4 g f d | c1 |
}
gauche = {
  c1 | c | c | c | f | c | g | g | c | c | c | c | f | c | g | c |
}
\score {
  \new PianoStaff <<
    \new Staff = "droite" { \clef treble \key c \major \time 4/4 \droite \bar "|." }
    \new Staff = "gauche" { \clef bass \key c \major \time 4/4 \gauche \bar "|." }
  >>
  \layout { }
}
