// Personal Finance Tracker - Client Interactions

function openModal(id) {
  const modal = document.getElementById(id);
  if (modal) {
    modal.classList.add('open');
    document.body.style.overflow = 'hidden';
  }
}

function closeModal(id) {
  const modal = document.getElementById(id);
  if (modal) {
    modal.classList.remove('open');
    document.body.style.overflow = '';
  }
}

// Close modals when clicking backdrop or hitting Escape
document.addEventListener('DOMContentLoaded', () => {
  document.querySelectorAll('.modal-overlay').forEach(overlay => {
    overlay.addEventListener('click', (e) => {
      if (e.target === overlay) {
        overlay.classList.remove('open');
        document.body.style.overflow = '';
      }
    });
  });

  document.addEventListener('keydown', (e) => {
    if (e.key === 'Escape') {
      document.querySelectorAll('.modal-overlay.open').forEach(modal => {
        modal.classList.remove('open');
      });
      document.body.style.overflow = '';
    }
  });

  // Filter category options based on Expense/Income selection
  const typeRadios = document.querySelectorAll('input[name="type"]');
  const categorySelect = document.getElementById('category_id');

  function filterCategories() {
    if (!categorySelect) return;
    const selectedType = document.querySelector('input[name="type"]:checked')?.value || 'expense';
    let firstVisibleSelected = false;

    Array.from(categorySelect.options).forEach(opt => {
      const optType = opt.getAttribute('data-type');
      if (!optType || optType === selectedType) {
        opt.style.display = '';
        if (!firstVisibleSelected) {
          opt.selected = true;
          firstVisibleSelected = true;
        }
      } else {
        opt.style.display = 'none';
      }
    });
  }

  typeRadios.forEach(r => r.addEventListener('change', filterCategories));
  filterCategories();

  // Filter edit category options based on edit Expense/Income selection
  const editTypeRadios = document.querySelectorAll('#editTransactionModal input[name="type"]');
  editTypeRadios.forEach(r => r.addEventListener('change', filterEditCategories));

  // Auto fade out toast alerts after 5 seconds
  const toasts = document.querySelectorAll('.alert-toast');
  if (toasts.length > 0) {
    setTimeout(() => {
      toasts.forEach(t => {
        t.style.transition = 'opacity 0.4s ease, transform 0.4s ease';
        t.style.opacity = '0';
        t.style.transform = 'translateY(-10px)';
        setTimeout(() => t.remove(), 400);
      });
    }, 5000);
  }

  // Initialize theme UI toggle state
  const currentTheme = document.documentElement.getAttribute('data-theme') || 'light';
  const themeSel = document.getElementById('themeSelect');
  if (themeSel) themeSel.value = currentTheme;

  // Setup Drag-and-Drop for Receipt OCR Zone
  const dropzone = document.getElementById('receiptDropzone');
  if (dropzone) {
    ['dragenter', 'dragover'].forEach(eventName => {
      dropzone.addEventListener(eventName, (e) => {
        e.preventDefault();
        e.stopPropagation();
        dropzone.classList.add('dragover');
      }, false);
    });

    ['dragleave', 'drop'].forEach(eventName => {
      dropzone.addEventListener(eventName, (e) => {
        e.preventDefault();
        e.stopPropagation();
        dropzone.classList.remove('dragover');
      }, false);
    });

    dropzone.addEventListener('drop', (e) => {
      const dt = e.dataTransfer;
      const files = dt.files;
      if (files && files.length > 0) {
        handleReceiptFile(files[0]);
      }
    });
  }
});

// Open modal and automatically trigger the receipt file picker
function openModalWithReceiptScanner() {
  openModal('addTransactionModal');
  const fileInput = document.getElementById('receiptFileInput');
  if (fileInput) {
    setTimeout(() => fileInput.click(), 250);
  }
}

// Filter categories in Edit Transaction Modal based on Type
function filterEditCategories() {
  const editCategorySelect = document.getElementById('edit_category_id');
  if (!editCategorySelect) return;
  const selectedType = document.querySelector('#editTransactionModal input[name="type"]:checked')?.value || 'expense';

  let firstMatch = null;
  Array.from(editCategorySelect.options).forEach(opt => {
    const optType = opt.getAttribute('data-type');
    if (!optType || optType === selectedType) {
      opt.style.display = '';
      if (!firstMatch) firstMatch = opt;
    } else {
      opt.style.display = 'none';
    }
  });

  // If current selection is hidden, select first valid option
  const currentSelected = editCategorySelect.options[editCategorySelect.selectedIndex];
  if (currentSelected && currentSelected.style.display === 'none' && firstMatch) {
    firstMatch.selected = true;
  }
}

// Pre-fill and open Edit Transaction Modal
function openEditTransactionModal(id, type, amount, date, categoryId, description, paymentMethod) {
  const form = document.getElementById('editTransactionForm');
  if (!form) return;

  form.action = `/transactions/${id}/edit`;

  // Set type radio
  const expRadio = document.getElementById('edit_type_expense');
  const incRadio = document.getElementById('edit_type_income');
  if (type === 'income' && incRadio) {
    incRadio.checked = true;
  } else if (expRadio) {
    expRadio.checked = true;
  }

  // Filter category dropdown to match type
  filterEditCategories();

  // Populate fields
  const amountInput = document.getElementById('edit_amount');
  if (amountInput) amountInput.value = parseFloat(amount).toFixed(2);

  const dateInput = document.getElementById('edit_date');
  if (dateInput) dateInput.value = date;

  const descInput = document.getElementById('edit_description');
  if (descInput) descInput.value = description || '';

  const catSelect = document.getElementById('edit_category_id');
  if (catSelect) catSelect.value = categoryId;

  const paySelect = document.getElementById('edit_payment_method');
  if (paySelect && paymentMethod) {
    for (let i = 0; i < paySelect.options.length; i++) {
      if (paySelect.options[i].value.toLowerCase() === paymentMethod.toLowerCase()) {
        paySelect.selectedIndex = i;
        break;
      }
    }
  }

  openModal('editTransactionModal');
}

function openEditFromButton(btn) {
  const id = btn.getAttribute('data-id');
  const type = btn.getAttribute('data-type');
  const amount = btn.getAttribute('data-amount');
  const date = btn.getAttribute('data-date');
  const categoryId = btn.getAttribute('data-category');
  const desc = btn.getAttribute('data-desc');
  const method = btn.getAttribute('data-method');
  openEditTransactionModal(id, type, amount, date, categoryId, desc, method);
}

// Handle Receipt File Upload and OCR Parsing
async function handleReceiptFile(file) {
  if (!file) return;

  const statusBox = document.getElementById('receiptScanStatus');
  const statusText = document.getElementById('receiptScanStatusText');
  const spinner = statusBox ? statusBox.querySelector('.scanner-spinner') : null;

  if (statusBox && statusText) {
    statusBox.style.display = 'flex';
    statusBox.className = 'receipt-scan-status loading';
    if (spinner) spinner.style.display = 'inline-block';
    statusText.innerText = `Scanning "${file.name}" with OCR...`;
  }

  const formData = new FormData();
  formData.append('file', file);

  try {
    const response = await fetch('/api/scan-receipt', {
      method: 'POST',
      body: formData
    });

    const data = await response.json();

    if (!response.ok || !data.success) {
      throw new Error(data.error || 'Failed to parse receipt.');
    }

    // Auto-fill the form fields
    if (data.amount && data.amount > 0) {
      const amountInput = document.getElementById('amount');
      if (amountInput) amountInput.value = data.amount.toFixed(2);
    }

    if (data.date) {
      const dateInput = document.getElementById('date');
      if (dateInput) dateInput.value = data.date;
    }

    if (data.description) {
      const descInput = document.getElementById('description');
      if (descInput) descInput.value = data.description;
    }

    // Default to Expense for receipts
    const expenseRadio = document.getElementById('type_expense');
    if (expenseRadio) {
      expenseRadio.checked = true;
      // Trigger category filtering
      const event = new Event('change');
      expenseRadio.dispatchEvent(event);
    }

    // Select matched category
    if (data.category_id) {
      const catSelect = document.getElementById('category_id');
      if (catSelect) {
        catSelect.value = data.category_id;
      }
    }

    // Select payment method
    if (data.payment_method) {
      const paySelect = document.getElementById('payment_method');
      if (paySelect) {
        for (let i = 0; i < paySelect.options.length; i++) {
          if (paySelect.options[i].value.toLowerCase().includes(data.payment_method.toLowerCase())) {
            paySelect.selectedIndex = i;
            break;
          }
        }
      }
    }

    // Update status to success
    if (statusBox && statusText) {
      statusBox.className = 'receipt-scan-status success';
      if (spinner) spinner.style.display = 'none';
      const amtStr = data.amount > 0 ? ` for $${data.amount.toFixed(2)}` : '';
      statusText.innerHTML = `✅ <strong>Parsed successfully!</strong> Detected <em>${data.description}</em>${amtStr}. Review below and save.`;
    }
  } catch (err) {
    if (statusBox && statusText) {
      statusBox.className = 'receipt-scan-status error';
      if (spinner) spinner.style.display = 'none';
      statusText.innerText = `⚠️ ${err.message || 'Error scanning receipt. Please enter details manually.'}`;
    }
  }
}

// Light & Dark Theme Controller
function changeTheme(theme) {
  document.documentElement.setAttribute('data-theme', theme);
  localStorage.setItem('fintrack_theme', theme);
  const sel = document.getElementById('themeSelect');
  if (sel) sel.value = theme;
}
