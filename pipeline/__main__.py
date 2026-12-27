"""python3 -m pipeline <what>

  status          the sources, how old our copy is, and whether the files are untouched
  news [source]   is there a newer version? changes nothing
  fetch [source]  take over new versions that are sound
  build           make data/knowledge.db again from the files (about 15 seconds)
  check           is the database right? stops with an error when it is not
  suggest [name]  possible Wikidata items for ingredients that have none, for you to choose from
  review [20]     is this link right? asks you about links at random, and remembers what you said
  report          build, check, and write docs/data-report.md and docs/data-dictionary.md
  update          fetch + report + write the encyclopedia again + all tests. This is the one you want
"""
import subprocess, sys
import yaml
from . import build, cards, fetch, quality, report, review, wikidata


def status():
    for f in sorted(cards.SOURCES.glob('*/source.yaml')):
        card = yaml.safe_load(f.read_text(encoding='utf-8'))
        wrong = cards.problems(f.parent, card)
        way = 'by script' if isinstance(card.get('fetch'), list) else 'by hand'
        print(f'{card["id"]:22} {card["retrieved"]}  {way:10} {"; ".join(wrong) or "in order"}')


def show(log):
    print(f'{log["ingredients"]} ingredients, {log["recipes"]} recipes, links by name: {log["links by name"]}, thrown away: {len(log["links thrown away"])}')


def check():
    have, wrong, _ = quality.check()
    for k, v in have.items():
        print(f'{v:>7,}  {k}')
    if wrong:
        sys.exit('WRONG:\n' + '\n'.join(wrong))


def make():
    try:
        return build.build()
    except ValueError as e:                                        # a file of ours that no longer fits the sources
        sys.exit(str(e))


def make_report():
    log = make()
    show(log)
    report.write(log)
    check()


def run(*command):
    print('$', *command, flush=True)
    if subprocess.run([sys.executable, *command], cwd=cards.ROOT).returncode:
        sys.exit(1)


def main():
    what, names = (sys.argv[1] if len(sys.argv) > 1 else ''), sys.argv[2:]
    if what == 'status': status()
    elif what == 'news': fetch.main(names, take=False)
    elif what == 'fetch': fetch.main(names)
    elif what == 'build': show(make())
    elif what == 'check': check()
    elif what == 'suggest': wikidata.suggest(names)
    elif what == 'review': review.main(names)
    elif what == 'report': make_report()
    elif what == 'update':
        failed = fetch.main(names)
        make_report()
        run('tools/build_encyclopedia.py')
        run('-m', 'unittest', 'discover', '-s', 'tests', '-t', '.')
        print(fetch.result(failed))                                # again, because the lines above pushed it off the screen
    else: print(__doc__)


if __name__ == '__main__':
    main()
