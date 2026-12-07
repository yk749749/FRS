var currentPage = 1;
var personCache = {};
var userOptions = [];
var personModal = null;

document.addEventListener('DOMContentLoaded', function () {
  personModal = new bootstrap.Modal(document.getElementById('person-modal'));
  loadOptions();
  loadList(1);

  document.getElementById('keyword').addEventListener('keyup', function (event) {
    if (event.key === 'Enter') loadList(1);
  });
  document.getElementById('department-filter').addEventListener('change', function () {
    loadList(1);
  });
  document.getElementById('status-filter').addEventListener('change', function () {
    loadList(1);
  });
});

function filterParams() {
  return {
    keyword: document.getElementById('keyword').value.trim(),
    department: document.getElementById('department-filter').value,
    status: document.getElementById('status-filter').value
  };
}

function queryString(params) {
  return Object.keys(params)
    .map(function (key) { return key + '=' + encodeURIComponent(params[key]); })
    .join('&');
}

async function loadOptions() {
  try {
    const resp = await fetch('/api/persons/options/');
    const json = await resp.json();
    if (json.status) {
      userOptions = json.data.users || [];
    }
  } catch (error) {
    userOptions = [];
  }
}

function renderUserSelect(selectedId, currentPersonId) {
  const select = document.getElementById('f-user');
  let html = '<option value="">不绑定</option>';
  userOptions.forEach(function (user) {
    const boundToOther = user.person_id && user.person_id !== currentPersonId;
    let label = user.username;
    if (boundToOther) {
      label += '（已绑定 ' + user.person_label + '）';
    } else if (user.person_id) {
      label += '（当前绑定）';
    }
    html += '<option value="' + user.id + '"' +
      (boundToOther ? ' disabled' : '') +
      (String(user.id) === String(selectedId) ? ' selected' : '') +
      '>' + escapeHtml(label) + '</option>';
  });
  select.innerHTML = html;
}

async function loadList(page) {
  currentPage = page;
  const params = filterParams();
  params.page = page;
  const url = '/api/persons/?' + queryString(params);
  const resp = await fetch(url);
  const json = await resp.json();

  if (!json.status) {
    toast(json.error || '加载失败', 'error');
    return;
  }

  const data = json.data;
  personCache = {};
  const tbody = document.getElementById('tbody');
  document.getElementById('person-total').textContent = data.total;

  if (!data.list.length) {
    tbody.innerHTML = '<tr><td colspan="7" class="text-center text-muted py-3">暂无数据</td></tr>';
  } else {
    tbody.innerHTML = data.list.map(function (person) {
      personCache[person.id] = person;
      const statusClass = person.status === 'active' ? 'bg-success' : 'bg-secondary';
      const faceBadge = person.face_count > 0
        ? '<span class="badge bg-info text-dark">已录入</span>'
        : '<span class="badge bg-light text-dark">未录入</span>';
      const username = person.username
        ? '<span class="badge bg-primary">' + escapeHtml(person.username) + '</span>'
        : '<span class="text-muted">-</span>';
      const faceButton = person.status !== 'active'
        ? '<button class="btn btn-sm btn-outline-success" disabled title="停用状态不能录入人脸">录入</button> '
        : (person.face_count > 0
          ? '<button class="btn btn-sm btn-outline-success" onclick="pickFace(' + person.id + ')">重录</button> ' +
            '<button class="btn btn-sm btn-outline-warning" onclick="deleteFace(' + person.id + ')">删脸</button> '
          : '<button class="btn btn-sm btn-outline-success" onclick="pickFace(' + person.id + ')">录入</button> ');
      const toggleText = person.status === 'active' ? '停用' : '启用';
      return '<tr>' +
        '<td>' + escapeHtml(person.code) + '</td>' +
        '<td>' + escapeHtml(person.name) + '</td>' +
        '<td>' + escapeHtml(person.department) + '</td>' +
        '<td><span class="badge ' + statusClass + '">' + escapeHtml(person.status_text) + '</span></td>' +
        '<td>' + username + '</td>' +
        '<td>' + faceBadge + '</td>' +
        '<td class="text-nowrap">' +
          '<button class="btn btn-sm btn-outline-primary" onclick="editPerson(' + person.id + ')">编辑</button> ' +
          faceButton +
          '<button class="btn btn-sm btn-outline-secondary" onclick="togglePerson(' + person.id + ')">' + toggleText + '</button> ' +
          '<button class="btn btn-sm btn-outline-danger" onclick="deletePerson(' + person.id + ')">删除</button>' +
        '</td>' +
      '</tr>';
    }).join('');
  }

  renderPager(data.page, data.pages);
}

function openForm() {
  document.getElementById('f-id').value = '';
  document.getElementById('f-code').value = '';
  document.getElementById('f-name').value = '';
  document.getElementById('f-department').value = '';
  document.getElementById('f-remark').value = '';
  document.getElementById('f-status').value = 'active';
  renderUserSelect(null, null);
  if (!userOptions.length) {
    loadOptions().then(function () { renderUserSelect(null, null); });
  }
  document.getElementById('person-modal-title').textContent = '新增人员';
  personModal.show();
}

function editPerson(id) {
  const person = personCache[id];
  if (!person) return;
  document.getElementById('f-id').value = person.id;
  document.getElementById('f-code').value = person.code;
  document.getElementById('f-name').value = person.name;
  document.getElementById('f-department').value = person.department;
  document.getElementById('f-remark').value = person.remark || '';
  document.getElementById('f-status').value = person.status;
  renderUserSelect(person.user_id, person.id);
  document.getElementById('person-modal-title').textContent = '编辑人员';
  personModal.show();
}

async function savePerson() {
  const payload = {
    id: document.getElementById('f-id').value || null,
    code: document.getElementById('f-code').value.trim(),
    name: document.getElementById('f-name').value.trim(),
    department: document.getElementById('f-department').value.trim(),
    status: document.getElementById('f-status').value,
    user_id: document.getElementById('f-user').value || null,
    remark: document.getElementById('f-remark').value.trim()
  };

  if (!payload.code || !payload.name || !payload.department) {
    toast('编号、姓名、部门不能为空', 'error');
    return;
  }

  const res = await postJSON('/api/persons/save/', payload);
  if (!res.status) {
    toast(res.error || '保存失败', 'error');
    if ((res.error || '').indexOf('编号') >= 0) document.getElementById('f-code').focus();
    return;
  }

  personModal.hide();
  toast('保存成功', 'success');
  loadOptions();
  loadList(currentPage);
}

async function togglePerson(id) {
  const person = personCache[id];
  if (!person) return;
  const action = person.status === 'active' ? '停用' : '启用';
  const extra = person.status === 'active'
    ? '停用后该人员不再参与识别比对，已录入的人脸会保留。'
    : '启用后该人员重新参与识别比对。';
  if (!confirm(action + '「' + person.name + '」？\n' + extra)) return;

  const res = await postForm('/api/persons/' + id + '/toggle/', new FormData());
  if (!res.status) {
    toast(res.error || '操作失败', 'error');
    return;
  }
  toast(res.data.message, 'success');
  loadList(currentPage);
}

async function deletePerson(id) {
  const person = personCache[id];
  if (!person) return;
  let message = '确定删除「' + person.code + ' ' + person.name + '」？\n' +
    '将同时删除 ' + person.face_count + ' 张人脸照片';
  if (person.log_count > 0) {
    message += '；历史识别记录会保留，但不再关联该人员';
  }
  if (person.username) {
    message += '；账号 ' + person.username + ' 将解除绑定';
  }
  message += '。';
  if (!confirm(message)) return;

  const res = await postForm('/api/persons/' + id + '/delete/', new FormData());
  if (!res.status) {
    toast(res.error || '删除失败', 'error');
    return;
  }
  toast(res.data.message || '已删除', 'success');
  loadList(currentPage);
}

function exportPersons() {
  const params = filterParams();
  window.location = '/api/persons/export/?' + queryString(params);
}

function resetFilters() {
  document.getElementById('keyword').value = '';
  document.getElementById('department-filter').value = '';
  document.getElementById('status-filter').value = '';
  loadList(1);
}

function renderPager(page, pages) {
  const pager = document.getElementById('pager');
  let html = '';
  for (let i = 1; i <= pages; i += 1) {
    html += '<li class="page-item ' + (i === page ? 'active' : '') + '">' +
      '<a class="page-link" href="#" onclick="loadList(' + i + '); return false;">' + i + '</a></li>';
  }
  pager.innerHTML = html;
}
