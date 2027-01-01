\version "2.24.0"
% When the Saints Go Marching In. Arrangement pour débuter, écrit pour l'appli.
droite = \transpose c c' {
  c4 e f | g1 ~ | g4 c e f | g1 ~ | g4 c e f | g2 e | c e | d1 ~ | d4 e e d | c2. c4 |
  e2 g4 g | f1 ~ | f2 e4 f | g2 e | c d | c1 ~ | c4 |
}
gauche = {
  r4 r2 | c1 | c | c | c | c | c | g | g | c | c | f | f | c | g | c ~ | c4 |
}
\score {
  \new PianoStaff <<
    \new Staff = "droite" { \clef treble \key c \major \time 4/4 \partial 2. \droite \bar "|." }
    \new Staff = "gauche" { \clef bass \key c \major \time 4/4 \partial 2. \gauche \bar "|." }
  >>
  \layout { }
}
