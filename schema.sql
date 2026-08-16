-- KURUMSAL VERİTABANI ŞEMASI

CREATE TABLE departmanlar (
    departman_id INT PRIMARY KEY,
    departman_adi VARCHAR(50),
    butce DECIMAL(15,2)
);

CREATE TABLE calisanlar (
    calisan_id INT PRIMARY KEY,
    ad_soyad VARCHAR(100),
    departman_id INT,
    maas DECIMAL(10,2),
    ise_giris_tarihi DATE,
    FOREIGN KEY (departman_id) REFERENCES departmanlar(departman_id)
);

CREATE TABLE musteriler (
    musteri_id INT PRIMARY KEY,
    sirket_adi VARCHAR(100),
    sehir VARCHAR(50),
    segment VARCHAR(20) -- Örn: 'Kurumsal', 'Kobi', 'Bireysel'
);

CREATE TABLE satislar (
    satis_id INT PRIMARY KEY,
    musteri_id INT,
    calisan_id INT,
    satis_tarihi DATE,
    tutar DECIMAL(15,2),
    FOREIGN KEY (musteri_id) REFERENCES musteriler(musteri_id),
    FOREIGN KEY (calisan_id) REFERENCES calisanlar(calisan_id)
);