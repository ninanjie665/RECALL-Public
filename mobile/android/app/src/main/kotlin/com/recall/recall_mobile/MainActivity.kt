package com.recall.recall_mobile

import android.security.keystore.KeyGenParameterSpec
import android.security.keystore.KeyProperties
import android.util.AtomicFile
import io.flutter.embedding.android.FlutterActivity
import io.flutter.embedding.engine.FlutterEngine
import io.flutter.plugin.common.MethodChannel
import java.io.File
import java.security.*
import java.security.interfaces.ECPublicKey
import java.security.spec.ECGenParameterSpec
import java.util.concurrent.Executors
import javax.crypto.*
import javax.crypto.spec.GCMParameterSpec

class MainActivity : FlutterActivity() {
    private val vault by lazy { KeyStore.getInstance("AndroidKeyStore").apply { load(null) } }
    private val worker = Executors.newSingleThreadExecutor()
    private val aes by lazy {
        vault.getKey("local", null) as? SecretKey ?: KeyGenerator.getInstance("AES","AndroidKeyStore").run {
            init(KeyGenParameterSpec.Builder("local", KeyProperties.PURPOSE_ENCRYPT or KeyProperties.PURPOSE_DECRYPT)
                .setBlockModes("GCM").setEncryptionPaddings("NoPadding").setKeySize(256).build())
            generateKey()
        }
    }
    private fun ByteArray.hex() = joinToString("") { "%02x".format(it) }
    private fun sign(data: Map<*,*>): String {
        if (!vault.containsAlias("device")) {
            val spec = KeyGenParameterSpec.Builder("device",KeyProperties.PURPOSE_SIGN)
                .setAlgorithmParameterSpec(ECGenParameterSpec("secp256r1")).setDigests("SHA-256").build()
            KeyPairGenerator.getInstance("EC","AndroidKeyStore").apply { initialize(spec) }.generateKeyPair()
        }
        val pub = (vault.getCertificate("device").publicKey as ECPublicKey).w
        val point = "04"+pub.affineX.toString(16).padStart(64,'0')+pub.affineY.toString(16).padStart(64,'0')
        val nonce = ByteArray(16).also { SecureRandom().nextBytes(it) }.hex()
        val digest = MessageDigest.getInstance("SHA-256").digest((data["body"] as String).toByteArray()).hex()
        val stamp = data["time"].toString()
        val message = listOf("RECALL-1",stamp,nonce,data["method"],data["path"],digest).joinToString("\n")
        val der = Signature.getInstance("SHA256withECDSA").run {
            initSign(vault.getKey("device",null) as PrivateKey)
            update(message.toByteArray())
            sign()
        }
        var pos = 2
        fun integer(): String {
            require(der[pos++].toInt()==2)
            val n = der[pos++].toInt()
            val value = der.copyOfRange(pos,pos+n).hex()
            pos += n
            return value.takeLast(64).padStart(64,'0')
        }
        return listOf(point,stamp,nonce,integer()+integer()).joinToString(".")
    }
    private fun fileOp(name:String, op:String, value:String?):String? {
        require(name.matches(Regex("[a-zA-Z0-9_-]+")))
        val file = AtomicFile(File(noBackupFilesDir,name))
        if(op=="erase"){ file.delete(); return null }
        val cipher = Cipher.getInstance("AES/GCM/NoPadding")
        if(op=="read"){
            val bytes = try { file.readFully() } catch(_:java.io.FileNotFoundException){ return null }
            cipher.init(Cipher.DECRYPT_MODE,aes,GCMParameterSpec(128,bytes,0,12))
            cipher.updateAAD(name.toByteArray())
            return String(cipher.doFinal(bytes,12,bytes.size-12),Charsets.UTF_8)
        }
        require(op=="save")
        cipher.init(Cipher.ENCRYPT_MODE,aes)
        cipher.updateAAD(name.toByteArray())
        val bytes=cipher.doFinal(requireNotNull(value).toByteArray())
        val out=file.startWrite()
        try { out.write(cipher.iv); out.write(bytes); file.finishWrite(out) }
        catch(e:Exception){ file.failWrite(out); throw e }
        return null
    }
    override fun configureFlutterEngine(engine:FlutterEngine){
        super.configureFlutterEngine(engine)
        MethodChannel(engine.dartExecutor.binaryMessenger,"recall/device").setMethodCallHandler { call,result ->
            worker.execute {
                try {
                    val args=call.arguments as Map<*,*>
                    val reply=if(call.method=="sign") sign(args) else fileOp(args["name"] as String,call.method,args["value"] as String?)
                    runOnUiThread { result.success(reply) }
                } catch (e:Exception) { runOnUiThread {result.error("device","本机密钥或存储不可用",null)} }
            }
        }
    }
    override fun onDestroy(){worker.shutdown();super.onDestroy()}
}
