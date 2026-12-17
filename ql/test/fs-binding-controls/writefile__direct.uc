import { writefile } from 'fs';
writefile('/tmp/example', 'demo');
writefile('/tmp/example');
writefile('/tmp/example', 'demo', 1);
