(() => {
  function labelTables(root) {
    root.querySelectorAll('.cp-table-wrap table').forEach(table => {
      const labels = [...table.querySelectorAll('thead th')].map(header => header.textContent.trim());
      table.querySelectorAll('tbody tr').forEach(row => {
        [...row.cells].forEach((cell, index) => {
          if (cell.colSpan === 1) cell.dataset.label = labels[index] || '';
        });
      });
    });
  }
  const main = document.querySelector('.cp-main');
  if (!main) return;
  labelTables(main);
  new MutationObserver(records => {
    if (records.some(record => [...record.addedNodes].some(node => node.nodeType === 1))) labelTables(main);
  }).observe(main, { childList: true, subtree: true });
})();
