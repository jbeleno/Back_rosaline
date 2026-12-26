INSERT INTO usuarios (id_usuario, correo, contraseña, rol, fecha_creacion, email_verificado) VALUES
    (1, 'Ana@ejemplo.com', 'hash-ana', 'cliente', '2026-01-01 00:00', 'S'),
    (2, 'beto@ejemplo.com', 'hash-beto', 'admin', '2026-01-01 00:00', 'N');
SELECT setval('usuarios_id_usuario_seq', 2);
INSERT INTO clientes (id_cliente, id_usuario, nombre, apellido, telefono, direccion) VALUES
    (1, 1, 'Ana', 'Ruiz', '3001234567', ' Calle 1 # 2-3 '),
    (2, 2, 'Beto', 'Gil', NULL, '');
INSERT INTO categorias (id_categoria, nombre, descripcion_corta, estado) VALUES (1, 'Tradicional', 'Corta', NULL);
INSERT INTO productos (id_producto, id_categoria, nombre, descripcion, cantidad, precio, estado) VALUES
    (1, 1, 'Oreo', 'Galleta', 10, 3.50, 'activo'),
    (2, 1, 'Vieja', 'Retirada', 0, 3.00, 'inactivo');
INSERT INTO carrito (id_carrito, id_cliente, estado) VALUES (1, 1, 'completado'), (2, 1, 'activo'), (3, 2, 'inactivo');
INSERT INTO detalle_carrito (id_carrito, id_producto, cantidad, precio_unitario, subtotal) VALUES
    (1, 1, 1, 3.50, 3.50), (2, 1, 2, 3.50, 7.00), (2, 1, 3, 3.50, 10.50);
INSERT INTO pedidos (id_pedido, id_cliente, estado, direccion_envio, fecha_pedido, metodo_pago, paypal_order_id) VALUES
    (1, 1, 'Entregado', 'Calle 1', '2026-01-05 21:30', 'PayPal', 'ORDEN-1'),
    (2, 1, 'Listo para recoger', 'Calle 1', '2026-01-06 10:00', 'Efectivo', NULL),
    (3, 1, 'pendiente', 'Calle 1', '2026-01-07 10:00', NULL, 'ORDEN-3'),
    (4, 1, 'pendiente', 'Calle 1', '2026-01-08 10:00', 'Efectivo', NULL),
    (5, 1, 'pendiente', 'Calle 1', '2026-01-09 10:00', 'PayPal', NULL),
    (6, 1, 'Pago confirmado', 'Calle 1', '2026-01-10 10:00', 'PayPal', NULL),
    (7, 1, 'Entregado', 'Calle 1', '2026-01-11 10:00', 'Tarjeta', NULL),
    (8, 1, 'pendiente', 'Calle 1', '2026-01-12 10:00', 'Tarjeta', 'ORDEN-8'),
    (9, 1, 'Pago confirmado', 'Calle 1', '2026-01-13 10:00', 'Efectivo', 'ORDEN-9');
INSERT INTO detalle_pedidos (id_pedido, id_producto, cantidad, precio_unitario, subtotal) VALUES
    (1, 1, 2, 3.50, 7.00), (1, 2, 1, 3.00, NULL), (3, 1, 1, 3.50, 99.00);
