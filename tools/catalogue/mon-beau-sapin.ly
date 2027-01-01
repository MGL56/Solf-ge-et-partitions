\version "2.24.0"
% Mon beau sapin. Arrangement pour débuter, écrit pour l'appli.
droite = \transpose c c' {
  c4 | f8. f16 f4. g8 | a8. a16 a4. a8 | g8 a bes4 e | g f r8 c' | c' a d'4. c'8 |
  c' bes bes4. bes8 | bes g c'4. bes8 | bes a a4 c | f8. f16 f4. g8 | a8. a16 a4. a8 |
  g8 a bes4 e | g f |
}
gauche = {
  r4 | f2. | f | c | f | f | c | c | f | f | f | c | c4 f |
}
\score {
  \new PianoStaff <<
    \new Staff = "droite" { \clef treble \key f \major \time 3/4 \partial 4 \droite \bar "|." }
    \new Staff = "gauche" { \clef bass \key f \major \time 3/4 \partial 4 \gauche \bar "|." }
  >>
  \layout { }
}
