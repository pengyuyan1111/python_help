// 初始化轮播图
const swiper = new Swiper('.swiper', {
    effect: 'coverflow',
    grabCursor: true,
    centeredSlides: true,
    slidesPerView: 3,
    initialSlide: 2,
    coverflowEffect: {
        rotate: 0,
        stretch: 50,
        depth: 400,
        modifier: 1,
        slideShadows: true
    },
    loop: true,
    speed: 600,
    autoplay: {
        delay: 3000,
        disableOnInteraction: false,
    },
    pagination: {
        el: '.swiper-pagination',
        clickable: true,
    },
    navigation: {
        nextEl: '.swiper-button-next',
        prevEl: '.swiper-button-prev',
    }
});

// 图片上传和预览功能
document.addEventListener('DOMContentLoaded', function() {
    const imageInput = document.getElementById('imageInput');
    const imagePreview = document.getElementById('imagePreview');
    const preview = document.getElementById('preview');
    const submitBtn = document.getElementById('submitBtn');
    const uploadForm = document.getElementById('uploadForm');

    // 点击上传区域触发文件选择
    document.querySelector('.border-dashed').addEventListener('click', function() {
        imageInput.click();
    });

    // 处理文件选择
    imageInput.addEventListener('change', function(e) {
        const file = e.target.files[0];
        if (file) {
            const reader = new FileReader();
            reader.onload = function(e) {
                preview.src = e.target.result;
                imagePreview.classList.remove('hidden');
                submitBtn.disabled = false;
            };
            reader.readAsDataURL(file);
        }
    });

    // 处理拖放
    const dropZone = document.querySelector('.border-dashed');
    dropZone.addEventListener('dragover', function(e) {
        e.preventDefault();
        this.classList.add('border-cyan-500');
    });

    dropZone.addEventListener('dragleave', function(e) {
        e.preventDefault();
        this.classList.remove('border-cyan-500');
    });

    dropZone.addEventListener('drop', function(e) {
        e.preventDefault();
        this.classList.remove('border-cyan-500');
        const file = e.dataTransfer.files[0];
        if (file && file.type.startsWith('image/')) {
            imageInput.files = e.dataTransfer.files;
            const reader = new FileReader();
            reader.onload = function(e) {
                preview.src = e.target.result;
                imagePreview.classList.remove('hidden');
                submitBtn.disabled = false;
            };
            reader.readAsDataURL(file);
        }
    });

    // 处理图片识别提交
    submitBtn.addEventListener('click', async function() {
        const formData = new FormData();
        formData.append('image', imageInput.files[0]);

        try {
            const response = await fetch('/api/recognize', {
                method: 'POST',
                body: formData
            });
            const result = await response.json();
            
            if (result.success) {
                alert(`识别结果：${result.category}\n置信度：${result.confidence}`);
            } else {
                alert('识别失败：' + result.error);
            }
        } catch (error) {
            alert('提交失败：' + error.message);
        }
    });

    // 处理表单提交
    uploadForm.addEventListener('submit', async function(e) {
        e.preventDefault();
        const formData = new FormData(this);
        
        try {
            const response = await fetch('/api/submit', {
                method: 'POST',
                body: formData
            });
            const result = await response.json();
            
            if (result.success) {
                alert('信息提交成功！');
                this.reset();
                imagePreview.classList.add('hidden');
                submitBtn.disabled = true;
            } else {
                alert('提交失败：' + result.error);
            }
        } catch (error) {
            alert('提交失败：' + error.message);
        }
    });
}); 