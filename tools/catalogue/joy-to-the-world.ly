\version "2.24.0"
% Joy to the World. Arrangement pour débuter, écrit pour l'appli.
droite = \transpose c c' {
  c'4 b8. a16 | g4. f8 | e4 d | c4. g8 | a4. a8 | b4. b8 | c'4. c'8 | c' b a g |
  g8. f16 e8 c' | c' b a g | g8. f16 e8 e | e e e e16 f | g4. f16 e | d8 d d d16 e |
  f4. e16 d | c8 c'4 a8 | g8. f16 e8 f | e4 d | c2 |
}
gauche = {
  c2 | c | g | c | f | g | c | c | c | c | c | c | c | g | g | c4 f | c2 | g | c |
}
\score {
  \new PianoStaff <<
    \new Staff = "droite" { \clef treble \key c \major \time 2/4 \droite \bar "|." }
    \new Staff = "gauche" { \clef bass \key c \major \time 2/4 \gauche \bar "|." }
  >>
  \layout { }
}
