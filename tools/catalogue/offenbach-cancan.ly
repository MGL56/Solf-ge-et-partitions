\version "2.24.0"
% Galop infernal (French cancan). Arrangement pour débuter, écrit pour l'appli.
droite = \transpose c c' {
  \repeat unfold 2 { c2 | d8 f e d | g4 g | g8 a e f | d4 d | d8 f e d | c c' b a |
  g f e d | c2 | d8 f e d | g4 g | g8 a e f | d4 d | d8 f e d | c g d e | c4 r | }
}
gauche = {
  \repeat unfold 2 { c4 g | g, g | c g | c g | g, g | g, g | c g | g, g | c g | g, g |
  c g | c g | g, g | g, g | c g, | c r | }
}
\score {
  \new PianoStaff <<
    \new Staff = "droite" { \clef treble \key c \major \time 2/4 \droite \bar "|." }
    \new Staff = "gauche" { \clef bass \key c \major \time 2/4 \gauche \bar "|." }
  >>
  \layout { }
}
