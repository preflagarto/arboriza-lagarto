import { attestProvenance } from '@actions/attest';
import { createHash } from 'node:crypto';
import { createReadStream } from 'node:fs';
import { writeFile } from 'node:fs/promises';
import { basename } from 'node:path';

const arquivo = process.env.ARQUIVO;
const hash = createHash('sha256');
for await (const bloco of createReadStream(arquivo)) {
  hash.update(bloco);
}

const { bundle } = await attestProvenance({
  subjects: [{ name: basename(arquivo), digest: { sha256: hash.digest('hex') } }],
  token: process.env.GH_TOKEN,
  skipWrite: true,
});

await writeFile(arquivo + '.sigstore.json', JSON.stringify(bundle) + '\n');
