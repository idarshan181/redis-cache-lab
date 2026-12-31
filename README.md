# Redis cache lab

Brief 08 from my System Design Build Plan ([docs/BRIEF.md](docs/BRIEF.md)). Language: Python.

There is a short video of this lab at [idarshan18.com/work](https://www.idarshan18.com/work). [docs/HOW-IT-WORKS.md](docs/HOW-IT-WORKS.md) explains the idea and the code.

## Run

    make up      # start dependencies (Postgres on localhost:5508)
    make test    # run the tests
    make dev     # run server on :8008 and visualiser on :5108
    make down    # stop and wipe local data

## What this shows

The first request goes all the way to the database. The next one comes back from Redis. To break it, send 20 requests at an empty cache: without protection each one can reach the database, and with request coalescing only one does.

## What I learned by breaking it

Not written yet. I fill this in after step 5 of [WALKTHROUGH.md](WALKTHROUGH.md).

## How this was built

I made this lab to learn the topic. I chose it and directed the work. Claude, an AI assistant, wrote the code and the docs. It is inspired by [redis-cache-demo](https://github.com/DarshanGupta17/redis-cache-demo).

The study notes are for me to write, not Claude: "Core rule in my own words" and the predictions in [PLAN.md](PLAN.md), and "What I learned by breaking it" above. Blank ones are still to do.

## Licence

[MIT](LICENSE). The bundled fonts and libraries in `viz/` keep their own licences, next to their files.
