## Problemas comunes

### Corrección de IP de NexusNET en Windows

En algunos casos, Windows puede eliminar o restablecer la dirección IP fija asignada al adaptador de red USB utilizado por **NexusNET**.

Si esto sucede, la conexión entre el ordenador y la pedalera puede dejar de funcionar correctamente.

Para restaurar la configuración de red, sigue estos pasos:

#### 1. Abrir PowerShell como administrador

Abre **PowerShell** en modo administrador.

#### 2. Identificar el adaptador de red

Ejecuta los siguientes comandos:

```powershell
Get-NetAdapter | Where-Object { $_.InterfaceDescription -match "TIPO DE ADAPTADOR" } | Format-Table Name,InterfaceDescription,Status,LinkSpeed
```

```powershell
Get-NetIPAddress -AddressFamily IPv4 | Format-Table InterfaceAlias,IPAddress,PrefixLength
```

**Importante:** Sustituye `TIPO DE ADAPTADOR` por el protocolo utilizado durante la instalación de NexusNET:

- **RNDIS**
- **NCM**
- **ECM**

Por ejemplo, si utilizas NCM:

```powershell
Get-NetAdapter | Where-Object { $_.InterfaceDescription -match "NCM" } | Format-Table Name,InterfaceDescription,Status,LinkSpeed
```

#### 3. Localizar el adaptador de la pedalera

Examina los resultados e identifica el nombre del adaptador de red correspondiente a la pedalera.

Generalmente, Windows asigna nombres como:

- `Ethernet`
- `Ethernet 2`
- `Ethernet 3`

El número puede variar según el ordenador y las conexiones de red existentes.

Anota el nombre exacto del adaptador.

#### 4. Restaurar la dirección IP fija

Una vez identificado el adaptador, ejecuta el siguiente comando, sustituyendo `NOMBRE` por su nombre:

```powershell
New-NetIPAddress -InterfaceAlias "NOMBRE" -IPAddress 192.168.7.1 -PrefixLength 24
```

**Ejemplo:**

Si el adaptador se llama `Ethernet 2`:

```powershell
New-NetIPAddress -InterfaceAlias "Ethernet 2" -IPAddress 192.168.7.1 -PrefixLength 24
```

> [!IMPORTANT]
> Antes de ejecutar el comando, verifica que `192.168.7.1` es la dirección prevista para el adaptador de Windows y que no está siendo utilizada por la pedalera.
>
> Si el adaptador ya tiene una configuración IPv4 incompatible, puede ser necesario corregirla antes de asignar la nueva dirección.

#### 5. Reiniciar la pedalera

Después de restaurar la dirección IP:

1. Reinicia la pedalera.
2. Espera a que NexusNET inicialice la conexión USB.
3. Comprueba que Windows reconoce el adaptador de red.
4. Intenta acceder nuevamente a la pedalera.

Si el problema estaba relacionado exclusivamente con la configuración IP, la conexión debería funcionar nuevamente.

#### Nota sobre Internet Connection Sharing (ICS)

> [!NOTE]
> Cuando se utiliza **Internet Connection Sharing (ICS)** de Windows, el adaptador compartido suele configurarse con la dirección `192.168.137.1`.
>
> En esta modalidad, Windows generalmente conserva la dirección IP fija asignada al adaptador.
>
> Por este motivo, el problema de pérdida de configuración suele ser menos frecuente cuando NexusNET utiliza ICS.