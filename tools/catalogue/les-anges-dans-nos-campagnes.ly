\version "2.24.0"
% Les Anges dans nos campagnes. Arrangement pour débuter, écrit pour l'appli.
droite = \transpose c c' {
  a4 a a c' | c'4. bes8 a2 | a4 g a c' | a4. g8 f2 | a4 a a c' | c'4. bes8 a2 |
  a4 g a c' | a4. g8 f2 | c'2 ( d'8 c' bes a | bes2 c'8 bes a g | a2 bes8 a g f |
  g4. ) c8 c2 | f4 g a bes | a2 g | c' ( d'8 c' bes a | bes2 c'8 bes a g | a2 bes8 a g f |
  g4. ) c8 c2 | f4 g a bes | a2 ( g ) | f1 |
}
gauche = {
  f1 | c2 f | f1 | c2 f | f1 | c2 f | f1 | c2 f | f bes, | g c | f bes, | c1 | f2 bes, |
  f c | f bes, | g c | f bes, | c1 | f2 bes, | f c | f1 |
}
\score {
  \new PianoStaff <<
    \new Staff = "droite" { \clef treble \key f \major \time 4/4 \droite \bar "|." }
    \new Staff = "gauche" { \clef bass \key f \major \time 4/4 \gauche \bar "|." }
  >>
  \layout { }
}
