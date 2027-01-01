\version "2.24.0"
% Oh My Darling, Clementine. Arrangement pour débuter, écrit pour l'appli.
droite = \transpose c c' {
  f8. f16 | f4 c a8. a16 | a4 f f8. a16 | c'4. c'8 bes a | g2 g8. a16 | bes4. bes8 a g |
  a4 f f8. a16 | g4. c8 e8. g16 | f2 |
}
gauche = {
  r4 | f2. | f | f | c | c | f | c | f2 |
}
\score {
  \new PianoStaff <<
    \new Staff = "droite" { \clef treble \key f \major \time 3/4 \partial 4 \droite \bar "|." }
    \new Staff = "gauche" { \clef bass \key f \major \time 3/4 \partial 4 \gauche \bar "|." }
  >>
  \layout { }
}
