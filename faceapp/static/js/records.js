var currentPage = 1;
var recordCache = {};
var recordModal = null;
var detailRecordId = null;

document.addEventListener('DOMContentLoaded', function () {
  recordModal = new bootstrap.Modal(document.getElementById('record-modal'));
  loadRecords(1);

  document.getElementById('result-filter').addEventListener('change', function () {
    loadRecords(1);
  });
  document.getElementById('department-filter').addEventListener('change', function () {
    loadRecords(1);
  });
  document.getElementById('record-keyword').addEventListener('keyup', function (event) {
    if (event.key === 'Enter') loadRecords(1);
  });
});

function resultClass(result) {
  const classes = {success: 'success', low: 'warning', unmatched: 'danger'};
  return classes[result] || 'secondary';
}

function filterParams() {
  return {
    result: document.getElementById('result-filter').value,
    department: document.getElementById('department-filter').value,
    date_from: document.getElementById('date-from').value,
    date_to: document.getElementById('date-to').value,
    keyword: document.getElementById('record-keyword').value.trim()
  };
}

function queryString(params) {
  return Object.keys(params)
    .map(function (key) { return key + '=' + encodeURIComponent(params[key]); })
    .join('&');
}

async function loadRecords(page) {
  const params = filterParams();
  if (params.date_from && params.date_to && params.date_from > params.date_to) {
    toast('开始日期不能晚于结束日期', 'error');
    return;
  }

  currentPage = page;
  const url = '/api/records/?' + queryString(Object.assign({}, params, {page: page}));

  let json;
  try {
    const resp = await fetch(url);
    json = await resp.json();
  } catch (error) {
    toast('网络异常，请检查服务是否启动', 'error');
    return;
  }
  if (!json.status) {
    toast(json.error || '加载失败', 'error');
    return;
  }

  const data = json.data;
  recordCache = {};
  const tbody = document.getElementById('record-body');
  document.getElementById('record-total').textContent = data.total;
  const colspan = window.FRS_IS_ADMIN ? 9 : 8;

  if (!data.list.length) {
    tbody.innerHTML = '<tr><td colspan="' + colspan + '" class="text-center text-muted py-3">暂无记录</td></tr>';
  } else {
    tbody.innerHTML = data.list.map(function (row) {
      recordCache[row.id] = row;
      const image = row.image
        ? '<img src="' + row.image + '" class="record-thumb" style="cursor:pointer" onclick="showDetail(' + row.id + ')" alt="抓拍图">'
        : '<span class="text-muted">-</span>';
      const selfBadge = row.is_self
        ? ' <span class="badge bg-warning text-dark">本人</span>'
        : '';
      const actions = window.FRS_IS_ADMIN
        ? '<td class="text-nowrap">' +
            '<button class="btn btn-sm btn-outline-primary" onclick="showDetail(' + row.id + ')">详情</button> ' +
            '<button class="btn btn-sm btn-outline-danger" onclick="deleteRecord(' + row.id + ')">删除</button>' +
          '</td>'
        : '';
      return '<tr>' +
        '<td>' + image + '</td>' +
        '<td>' + escapeHtml(row.time) + '</td>' +
        '<td>' + escapeHtml(row.name) + selfBadge + '</td>' +
        '<td>' + escapeHtml(row.code) + '</td>' +
        '<td>' + escapeHtml(row.department) + '</td>' +
        '<td>' + (row.distance === null ? '-' : row.distance) + '</td>' +
        '<td><span class="badge bg-' + resultClass(row.result) + '">' + escapeHtml(row.result_text) + '</span></td>' +
        '<td>' + escapeHtml(row.operator) + '</td>' +
        actions +
      '</tr>';
    }).join('');
  }

  renderPager(data.page, data.pages);
}

function showDetail(id) {
  const row = recordCache[id];
  if (!row) return;
  detailRecordId = row.id;

  const image = document.getElementById('detail-image');
  if (row.image) {
    image.src = row.image;
    image.style.display = '';
  } else {
    image.removeAttribute('src');
    image.style.display = 'none';
  }
  document.getElementById('detail-id').textContent = row.id;
  document.getElementById('detail-time').textContent = row.time;
  document.getElementById('detail-result').textContent = row.result_text;
  document.getElementById('detail-name').textContent = row.name;
  document.getElementById('detail-code').textContent = row.code;
  document.getElementById('detail-department').textContent = row.department;
  document.getElementById('detail-distance').textContent =
    row.distance === null ? '-' : row.distance;
  document.getElementById('detail-similarity').textContent =
    row.similarity === null ? '-' : row.similarity + '%';
  document.getElementById('detail-operator').textContent = row.operator;
  document.getElementById('detail-bound').textContent = row.bound_username || '-';
  recordModal.show();
}

async function deleteRecord(id) {
  const row = recordCache[id];
  if (!row) return;
  if (!confirm('删除 ' + row.time + ' 的这条记录？抓拍图会一并删除。')) return;
  await doDeleteRecord(id);
}

async function deleteRecordFromModal() {
  if (!detailRecordId) return;
  if (!confirm('删除当前记录？抓拍图会一并删除。')) return;
  const id = detailRecordId;
  recordModal.hide();
  await doDeleteRecord(id);
}

async function doDeleteRecord(id) {
  const res = await postForm('/api/records/' + id + '/delete/', new FormData());
  if (!res.status) {
    toast(res.error || '删除失败', 'error');
    return;
  }
  toast(res.data.message || '记录已删除', 'success');
  loadRecords(currentPage);
}

async function clearRecords() {
  const word = prompt('此操作会删除全部识别记录及抓拍图，且无法恢复。\n请输入“清空”确认：');
  if (word !== '清空') {
    if (word !== null) toast('输入不匹配，已取消', 'error');
    return;
  }
  const res = await postJSON('/api/records/clear/', {});
  if (!res.status) {
    toast(res.error || '清空失败', 'error');
    return;
  }
  toast('已清空 ' + res.data.deleted + ' 条记录', 'success');
  loadRecords(1);
}

function exportRecords() {
  const params = filterParams();
  window.location = '/api/records/export/?' + queryString(params);
}

function resetRecordFilters() {
  document.getElementById('result-filter').value = '';
  document.getElementById('department-filter').value = '';
  document.getElementById('date-from').value = '';
  document.getElementById('date-to').value = '';
  document.getElementById('record-keyword').value = '';
  loadRecords(1);
}

function renderPager(page, pages) {
  const pager = document.getElementById('record-pager');
  let html = '';
  for (let i = 1; i <= pages; i += 1) {
    html += '<li class="page-item ' + (i === page ? 'active' : '') + '">' +
      '<a class="page-link" href="#" onclick="loadRecords(' + i + '); return false;">' + i + '</a></li>';
  }
  pager.innerHTML = html;
}
