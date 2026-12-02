const TERMS: { term: string; meaning: string }[] = [
  { term: 'Bond', meaning: 'Money that is lent. If a disaster happens, the lender can lose some or all of it.' },
  { term: 'Unit', meaning: 'The counting step used for amounts. Here it is a test unit, not real money.' },
  { term: 'Chance', meaning: 'How likely something is, written as a percentage. 1% means about 1 time in 100.' },
  { term: 'Total loss', meaning: 'What the two bonds lose added together.' },
  { term: 'The line (threshold, T)', meaning: 'A level of total loss that you choose to watch. Two of the answers depend on it.' },
  { term: 'Final answer', meaning: 'Every possible outcome was listed, so the engine can give one exact number.' },
  { term: 'Only a range', meaning: 'Some chances are not listed, so the engine can only say the answer lies between two numbers. It never guesses.' },
  { term: 'Made-up (synthetic)', meaning: 'Invented for teaching. It does not describe any real place or contract.' },
]

export function Glossary() {
  return (
    <dl className="grid gap-x-8 gap-y-3 text-sm sm:grid-cols-2">
      {TERMS.map(({ term, meaning }) => (
        <div key={term}>
          <dt className="font-medium text-slate-900">{term}</dt>
          <dd className="text-slate-600">{meaning}</dd>
        </div>
      ))}
    </dl>
  )
}
