const samples = new Map(require('./replay.json').map(row => [row.id, row.artifact]));
module.exports = class WorkbenchReplay {
  id() { return 'workbench-replay'; }
  async callApi(id) {
    if (!samples.has(id)) throw new Error('Unknown replay sample: ' + id);
    return {output: samples.get(id)};
  }
};
